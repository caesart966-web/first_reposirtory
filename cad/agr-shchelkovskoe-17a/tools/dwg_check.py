"""Проверка DWG после конвертера (AC1018..AC1032, R2004+) без сторонних программ.

    python3 dwg_check.py <файл.dwg> <исходный.dxf>

Читает карту разделов, распаковывает страницы, сверяет CRC каждого объекта, число объектов
по типам с DXF и ищет все надписи и имена слоёв DXF (UTF-16, при любом сдвиге бит) в потоке
объектов. Так видно, что конвертер ничего не потерял и не испортил кириллицу.
"""
import collections, re, struct, sys

import numpy as np


def lit_len(src, i):
    b = src[i]; i += 1
    if 0x01 <= b <= 0x0F:
        return b + 3, 0, i
    if b == 0:
        t = 0x0F
        while src[i] == 0:
            t += 0xFF; i += 1
        t += src[i]; i += 1
        return t + 3, 0, i
    return 0, (b if b & 0xF0 else 0), i


def long_off(src, i):
    b = src[i]; i += 1; t = 0
    if b == 0:
        t = 0xFF
        while src[i] == 0:
            t += 0xFF; i += 1
        b = src[i]; i += 1
    return t + b, i


def two_off(src, i):
    a, b = src[i], src[i + 1]
    return (a >> 2) | (b << 6), a & 3, i + 2


def decompress(src, size):
    dst = bytearray(); i = 0
    n, op, i = lit_len(src, i)
    dst += src[i:i + n]; i += n
    op = 0
    while i < len(src):
        if op == 0:
            op = src[i]; i += 1
        if op >= 0x40:
            cb = ((op & 0xF0) >> 4) - 1; o2 = src[i]; i += 1
            co = (o2 << 2) | ((op & 0x0C) >> 2)
            if op & 3:
                ll = op & 3; op = 0
            else:
                ll, op, i = lit_len(src, i)
        elif 0x21 <= op <= 0x3F:
            cb = op - 0x1E; co, ll, i = two_off(src, i)
            if ll: op = 0
            else: ll, op, i = lit_len(src, i)
        elif op == 0x20:
            cb, i = long_off(src, i); cb += 0x21; co, ll, i = two_off(src, i)
            if ll: op = 0
            else: ll, op, i = lit_len(src, i)
        elif 0x12 <= op <= 0x1F:
            cb = (op & 0x0F) + 2; co, ll, i = two_off(src, i); co += 0x3FFF
            if ll: op = 0
            else: ll, op, i = lit_len(src, i)
        elif op == 0x10:
            cb, i = long_off(src, i); cb += 9; co, ll, i = two_off(src, i); co += 0x3FFF
            if ll: op = 0
            else: ll, op, i = lit_len(src, i)
        elif op == 0x11:
            break
        else:
            raise ValueError('opcode %x' % op)
        s = len(dst) - co - 1
        for k in range(cb):
            dst.append(dst[s + k])
        dst += src[i:i + ll]; i += ll
    assert len(dst) >= size, (len(dst), size)
    return bytes(dst[:size])


def header(b):
    h = bytearray(b[0x80:0x80 + 0x6C]); seed = 1
    for k in range(len(h)):
        seed = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
        h[k] ^= (seed >> 16) & 0xFF
    assert h[:11] == b'AcFssFcAJMB', h[:12]
    return dict(pmap_id=struct.unpack_from('<I', h, 0x50)[0], pmap_addr=struct.unpack_from('<Q', h, 0x54)[0] + 0x100,
                smap_id=struct.unpack_from('<I', h, 0x5C)[0])


def sys_page(b, addr, typ):
    t, dsz, csz, ct, _ = struct.unpack_from('<5I', b, addr)
    assert t == typ, hex(t)
    return decompress(b[addr + 20:addr + 20 + csz], dsz) if ct == 2 else b[addr + 20:addr + 20 + dsz]


def sections(b):
    h = header(b)
    pm = sys_page(b, h['pmap_addr'], 0x41630E3B)
    pages, addr, k = {}, 0x100, 0
    while k + 8 <= len(pm):
        num, size = struct.unpack_from('<ii', pm, k); k += 8
        if num >= 0:
            pages[num] = addr
        else:
            k += 16
        addr += size
    sm = sys_page(b, pages[h['smap_id']], 0x4163003B)
    nd = struct.unpack_from('<I', sm, 0)[0]; k = 20; out = {}
    for _ in range(nd):
        size, npg, maxd, _u, comp, sid, enc = struct.unpack_from('<QIIIIII', sm, k); k += 32
        name = sm[k:k + 64].split(b'\0')[0].decode('ascii', 'replace'); k += 64
        plist = []
        for _ in range(npg):
            pn, dsz, so = struct.unpack_from('<IIQ', sm, k); k += 16
            plist.append((pn, dsz, so))
        data = bytearray(size)
        for pn, dsz, so in plist:
            a = pages[pn]
            ph = bytearray(b[a:a + 32]); sec = 0x4164536B ^ a
            for j in range(0, 32, 4):
                v = struct.unpack_from('<I', ph, j)[0] ^ sec; struct.pack_into('<I', ph, j, v)
            ptype, snum, csz, psz, sofs = struct.unpack_from('<IIIIQ', ph, 0)
            assert ptype == 0x4163043B
            raw = b[a + 32:a + 32 + csz]
            n = min(maxd, size - sofs)                 # распакованная страница = maxd, последняя короче
            chunk = decompress(raw, n) if comp == 2 else raw[:n]
            data[sofs:sofs + n] = chunk[:n]
        out[name] = (bytes(data), enc)
    return out



def utf16_strings(buf, minlen=3):
    bits = np.unpackbits(np.frombuffer(buf, dtype=np.uint8))
    found = set()
    for sh in range(8):
        bb = np.packbits(bits[sh:]).tobytes()
        for start in (0, 1):
            seg = bb[start:]
            seg = seg[:len(seg) // 2 * 2]
            for m in re.finditer(rb'(?:[\x20-\x7e]\x00|[\xa0-\xff]\x00|[\x00-\xff]\x04|[\x00-\x7f]\x20|\x16\x21|[\x00-\xff]\x22){%d,}' % minlen, seg):
                if m.start() % 2:
                    continue
                found.add(m.group(0).decode('utf-16le'))
    return found

def crc16(data, seed=0xC0C1):
    crc = seed
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc

def handle_offsets(hm):
    out, k = [], 0
    while k + 2 <= len(hm):
        sz = (hm[k] << 8) | hm[k + 1]
        if sz <= 2: break
        end = k + sz; k += 2; h = 0; o = 0
        while k < end:
            v, sh = 0, 0
            while True:
                c = hm[k]; k += 1; v |= (c & 0x7F) << sh; sh += 7
                if not c & 0x80: break
            h += v
            v, sh = 0, 0
            while True:
                c = hm[k]; k += 1
                if c & 0x80:
                    v |= (c & 0x7F) << sh; sh += 7
                else:
                    neg = c & 0x40; v |= (c & 0x3F) << sh
                    if neg: v = -v
                    break
            o += v; out.append((h, o))
        k = end + 2
    return out

def bits_reader(buf, pos):
    class R:
        def __init__(s): s.p = pos * 8
        def bit(s):
            b = (buf[s.p >> 3] >> (7 - (s.p & 7))) & 1; s.p += 1; return b
        def bits(s, n):
            v = 0
            for _ in range(n): v = (v << 1) | s.bit()
            return v
        def byte(s): return s.bits(8)
    return R()

def objects(objsec, hm):
    res = []; bad = 0
    for h, o in handle_offsets(hm):
        k = o; size = 0; sh = 0
        while True:
            w = objsec[k] | (objsec[k + 1] << 8); k += 2
            size |= (w & 0x7FFF) << sh; sh += 15
            if not w & 0x8000: break
        hs = 0; sh = 0
        while True:
            c = objsec[k]; k += 1; hs |= (c & 0x7F) << sh; sh += 7
            if not c & 0x80: break
        data_start = k
        crc = objsec[k + size] | (objsec[k + size + 1] << 8)
        ok = crc16(objsec[o:k + size]) == crc
        r = bits_reader(objsec, data_start)
        code = r.bits(2)
        if code == 0: t = r.byte()
        elif code == 1: t = r.byte() + 0x1F0
        else: lo = r.byte(); hi = r.byte(); t = lo | (hi << 8)
        res.append((h, t, ok, size))
        bad += not ok
    return res, bad

NAMES = {1: 'TEXT', 2: 'ATTRIB', 3: 'ATTDEF', 4: 'BLOCK', 5: 'ENDBLK', 7: 'INSERT', 17: 'ARC', 18: 'CIRCLE', 19: 'LINE',
         20: 'DIM_ORD', 21: 'DIM_LIN', 22: 'DIM_ALIGN', 23: 'DIM_ANG3', 24: 'DIM_ANG2', 25: 'DIM_RAD', 26: 'DIM_DIAM',
         27: 'POINT', 31: 'SOLID', 44: 'MTEXT', 51: 'LAYER', 53: 'STYLE', 57: 'LTYPE', 77: 'LWPOLYLINE', 78: 'HATCH',
         49: 'BLOCK_HEADER', 42: 'DICTIONARY', 79: 'XRECORD', 69: 'DIMSTYLE'}

def main(dwg, dxf):
    import ezdxf
    b = open(dwg, 'rb').read()
    secs = sections(b)
    res, bad = objects(secs['AcDb:AcDbObjects'][0], secs['AcDb:Handles'][0])
    c = collections.Counter(NAMES.get(t, t) for _, t, _, _ in res)
    d = ezdxf.readfile(dxf)
    dc = collections.Counter(e.dxftype() for e in d.entitydb.values())
    print('==', dwg.split('/')[-1], b[:6].decode(), '| объектов', len(res), '| CRC с ошибкой', bad)
    ok = bad == 0
    for k in ('TEXT', 'MTEXT', 'LWPOLYLINE', 'HATCH', 'CIRCLE', 'LINE', 'INSERT', 'SOLID', 'POINT', 'LAYER', 'STYLE'):
        same = c.get(k, 0) == dc.get(k, 0); ok &= same
        print('   %-11s DWG %6d  DXF %6d %s' % (k, c.get(k, 0), dc.get(k, 0), '' if same else '  <-- расходится'))
    nd = sum(v for k, v in c.items() if str(k).startswith('DIM_')); ok &= nd == dc.get('DIMENSION', 0)
    print('   DIMENSION   DWG %6d  DXF %6d' % (nd, dc.get('DIMENSION', 0)))
    strs = utf16_strings(secs['AcDb:AcDbObjects'][0])
    texts = [e.dxf.text for e in d.entitydb.values() if e.dxftype() == 'TEXT']
    texts += [e.text for e in d.entitydb.values() if e.dxftype() == 'MTEXT']
    layers = [l.dxf.name for l in d.layers]
    miss = [t for t in texts + layers if len(t) >= 3 and not any(t in s for s in strs)]
    ok &= not miss
    print('   надписей и слоёв %d, не найдено %d' % (len(texts) + len(layers), len(miss)), miss[:8])
    print('   ИТОГ:', 'совпадает' if ok else 'ЕСТЬ РАСХОЖДЕНИЯ')
    return ok


if __name__ == '__main__':
    sys.exit(0 if main(sys.argv[1], sys.argv[2]) else 1)
