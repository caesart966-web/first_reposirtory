"""Благоустройство НПМ и ВПМ — в границах участка (проверка заказчика 02.12.2026: «благоустройство — до 29 см»).

    python3 fix_vpm_ground_boundary.py <Territory.geojson> <ВПМ благоустройства.zip> <НПМ.zip> <папка вывода>

Рельеф благоустройства строился по контуру, приближённо повторяющему границу ГПЗУ: вдоль главного фасада он выходил
за участок на 0,29 м, у северо-западной стороны — на 0,22 м, у входящих углов границы — на 0,06–0,10 м (тот же
контур в НПМ). Исправление:
  * тело рельефа (верх и боковые стенки, 142 грани — одинаково в ВПМ и НПМ) перестраивается по пересечению своего
    следа с участком: треугольники верха, задевающие границу, режутся по ней, новые вершины получают отметку,
    нормаль и развёртку из исходного треугольника (барицентрически); боковые стенки, выходившие за границу,
    заменяются стенками по новому контуру до прежнего низа;
  * у мелких элементов (бортовой камень и т. п.) вершины за границей переносятся на неё: у главного фасада — на линию
    фасада по перпендикуляру (включая уступ границы у восточного угла, иначе треугольник от вершины в уступе резал
    угол), в остальных местах — на ближайшую точку границы; сплющенные в линию треугольники удаляются;
  * коллизии ВПМ (UCX) пересобираются по обрезанному рельефу (fix_vpm.rebuild_ground_ucx).
Точка вставки — из GeoJSON благоустройства ВПМ, у рельефа НПМ та же (перенос узла модели). Остальные файлы
архивов — байт в байт.
"""
import json
import os
import sys
import zipfile

import numpy as np
import shapely
import trimesh
from shapely.geometry import MultiPoint, Point, Polygon, shape
from shapely.ops import nearest_points, unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fbxio  # noqa: E402
import ground_mesh  # noqa: E402
from fix_vpm import edges, rebuild_ground_ucx  # noqa: E402

FACADE = (np.array([16803.66, 15592.46]), np.array([16823.86, 15601.95]))   # граница вдоль главного фасада, МСК-77


class Mesh:
    """Треугольная сетка FBX с атрибутами на углах: нормаль, W нормали, UV (значением), цвет (значением)."""

    def __init__(self, g):
        self.g = g
        self.V = np.array(g.one('Vertices').props[0].value, float).reshape(-1, 3)
        pvi = np.array(g.one('PolygonVertexIndex').props[0].value)
        assert len(pvi) % 3 == 0 and (pvi[2::3] < 0).all()
        self.T = np.where(pvi < 0, ~pvi, pvi).reshape(-1, 3)
        ln = g.one('LayerElementNormal')
        self.N = np.array(ln.one('Normals').props[0].value, float).reshape(-1, 3, 3)
        self.NW = np.array(ln.one('NormalsW').props[0].value, float).reshape(-1, 3)
        uv = g.one('LayerElementUV')
        self.UV = np.array(uv.one('UV').props[0].value, float).reshape(-1, 2)[
            np.array(uv.one('UVIndex').props[0].value)].reshape(-1, 3, 2)
        self.col = g.find('LayerElementColor')
        if self.col:
            c = self.col[0]
            self.C = np.array(c.one('Colors').props[0].value, float).reshape(-1, 4)[
                np.array(c.one('ColorIndex').props[0].value)].reshape(-1, 3, 4)
        for le in g.kids:
            if le.name == 'LayerElementMaterial':
                assert le.one('MappingInformationType').props[0].value == 'AllSame'

    def write(self):
        g = self.g
        used = np.unique(self.T)
        remap = -np.ones(len(self.V), int)
        remap[used] = np.arange(len(used))
        V, T = self.V[used], remap[self.T]
        g.one('Vertices').props[0].set([float(x) for x in V.ravel()])
        pvi = []
        for t in T:
            pvi += [int(t[0]), int(t[1]), ~int(t[2])]
        g.one('PolygonVertexIndex').props[0].set(pvi)
        g.one('Edges').props[0].set(edges(pvi))
        ln = g.one('LayerElementNormal')
        ln.one('Normals').props[0].set([float(x) for x in self.N.ravel()])
        ln.one('NormalsW').props[0].set([float(x) for x in self.NW.ravel()])
        uv = g.one('LayerElementUV')
        U, ui = np.unique(self.UV.reshape(-1, 2).round(6), axis=0, return_inverse=True)
        uv.one('UV').props[0].set([float(x) for x in U.ravel()])
        uv.one('UVIndex').props[0].set([int(i) for i in ui.ravel()])
        if self.col:
            c = self.col[0]
            Cv, ci = np.unique(self.C.reshape(-1, 4).round(6), axis=0, return_inverse=True)
            c.one('Colors').props[0].set([float(x) for x in Cv.ravel()])
            c.one('ColorIndex').props[0].set([int(i) for i in ci.ravel()])

    def keep(self, mask):
        self.T, self.N, self.NW, self.UV = self.T[mask], self.N[mask], self.NW[mask], self.UV[mask]
        if self.col:
            self.C = self.C[mask]

    def add(self, xyz, nrm, uv, col=None):
        """Новые треугольники: xyz (n,3,3), нормали (n,3,3), uv (n,3,2) — вершины не делятся."""
        n = len(xyz)
        base = len(self.V)
        self.V = np.vstack([self.V, xyz.reshape(-1, 3)])
        self.T = np.vstack([self.T, base + np.arange(3 * n).reshape(n, 3)])
        self.N = np.vstack([self.N, nrm])
        self.NW = np.vstack([self.NW, np.ones((n, 3))])
        self.UV = np.vstack([self.UV, uv])
        if self.col:
            self.C = np.vstack([self.C, col if col is not None else np.ones((n, 3, 4))])


def components(T, nv):
    tm = trimesh.Trimesh(np.zeros((nv, 3)), T, process=False)
    return trimesh.graph.connected_component_labels(tm.face_adjacency, node_count=len(T))


def bary(tri2, p):
    a, b, c = tri2
    m = np.array([[b[0] - a[0], c[0] - a[0]], [b[1] - a[1], c[1] - a[1]]])
    l1, l2 = np.linalg.solve(m, np.asarray(p) - a)
    return np.array([1 - l1 - l2, l1, l2])


def rebuild_terrain(M, faces, ins, site):
    """Тело рельефа (faces — его грани): верх режется по участку, стенки — по новому контуру."""
    V = M.V
    n = np.cross(V[M.T[faces, 1]] - V[M.T[faces, 0]], V[M.T[faces, 2]] - V[M.T[faces, 0]])
    nz = n[:, 2] / np.linalg.norm(n, axis=1)
    top, side = faces[nz > 0.3], faces[np.abs(nz) <= 0.3]
    assert len(top) + len(side) == len(faces)
    zbot = float(V[M.T[side]][:, :, 2].min())
    W = V[:, :2] + ins
    new_xyz, new_n, new_uv = [], [], []
    keep = np.ones(len(M.T), bool)
    keep[faces] = False
    pieces = []
    for k in top:
        tri = W[M.T[k]]
        poly = Polygon(tri)
        if site.buffer(1e-7).contains(poly):
            keep[k] = True
            pieces.append(poly)
            continue
        clip = poly.intersection(site)
        if clip.is_empty or clip.area < 1e-8:
            continue
        for part in getattr(clip, 'geoms', [clip]):
            if part.geom_type != 'Polygon' or part.area < 1e-8:
                continue
            pieces.append(part)
            for t in shapely.constrained_delaunay_triangles(part).geoms:
                pts = np.array(t.exterior.coords)[:3]
                if Polygon(pts).area < 1e-9:
                    continue
                if not t.exterior.is_ccw:
                    pts = pts[::-1]
                B = np.array([bary(tri, p) for p in pts])
                xyz = np.c_[pts - ins, B @ V[M.T[k], 2]]
                nn = B @ M.N[k]
                nn /= np.linalg.norm(nn, axis=1)[:, None]
                new_xyz.append(xyz); new_n.append(nn); new_uv.append(B @ M.UV[k])
    # стенки: прежние, целиком внутри участка, остаются; остальные — по новому контуру
    fp = unary_union(pieces).buffer(0)
    assert fp.geom_type == 'Polygon', fp.geom_type
    ring = fp.exterior
    kept_segs = []
    for k in side:
        seg = MultiPoint(W[M.T[k]]).convex_hull
        if site.buffer(1e-6).contains(seg) and ring.buffer(1e-4).contains(seg):
            keep[k] = True
            kept_segs.append(seg)
    covered = unary_union(kept_segs).buffer(2e-4) if kept_segs else Polygon()

    def ztop(p):
        for k in top:
            tri = W[M.T[k]]
            if Polygon(tri).buffer(1e-6).contains(Point(p)):
                return float(bary(tri, p) @ V[M.T[k], 2])
        raise ValueError(p)

    old_side = [(MultiPoint(W[M.T[k]]).convex_hull, k) for k in side]
    coords = np.array(ring.coords)
    if not ring.is_ccw:
        coords = coords[::-1]
    for a, b in zip(coords[:-1], coords[1:]):
        seg = shapely.LineString([a, b])
        if seg.length < 1e-6 or covered.contains(seg):
            continue
        za, zb = ztop(a), ztop(b)
        out = np.array([b[1] - a[1], -(b[0] - a[0])]) / np.linalg.norm(b - a)      # наружу при обходе против часовой
        nn = np.tile(np.r_[out, 0.0], (3, 1))
        src = min(old_side, key=lambda s: s[0].distance(seg))[1]                       # развёртка — ближайшей стенки
        uv0 = M.UV[src].mean(0)
        A3, B3 = np.r_[a - ins, za], np.r_[b - ins, zb]
        A0, B0 = np.r_[a - ins, zbot], np.r_[b - ins, zbot]
        for t in ((A3, A0, B0), (A3, B0, B3)):
            new_xyz.append(np.array(t)); new_n.append(nn); new_uv.append(np.tile(uv0, (3, 1)))
    M.keep(keep)
    M.add(np.array(new_xyz), np.array(new_n), np.array(new_uv))
    return len(top), len(side), len(new_xyz), float(fp.difference(site).area), keep


def snap_items(M, faces, ins, site):
    """Мелкие элементы, задевающие границу: вершины — на границу. У главного фасада — на линию фасада по
    перпендикуляру, в том числе вершины в уступе границы у восточного угла (иначе грань элемента от вершины в уступе
    до вершины на линии резала угол границы); в остальных местах — вершины за границей на ближайшую её точку.
    Элементы целиком внутри участка не трогаются."""
    a, b = FACADE
    d = (b - a) / np.linalg.norm(b - a)
    n_in = np.array([-d[1], d[0]])
    L = np.linalg.norm(b - a)
    W = M.V[:, :2] + ins
    lab = components(M.T, len(M.V))
    sb = site.buffer(1e-6)
    moved, depth, done = 0, 0.0, set()
    for c in np.unique(lab[faces]):
        idx = np.unique(M.T[lab == c])
        if all(sb.contains(Point(W[i])) for i in idx) and \
                sb.contains(unary_union([MultiPoint(W[t]).convex_hull for t in M.T[lab == c]])):
            continue
        for i in idx:
            if i in done:
                continue
            done.add(i)
            p = W[i]
            s, t = (p - a) @ n_in, (p - a) @ d
            if s < -1e-6 and -0.5 < t < L + 1.0:
                W[i] = p - s * n_in
                moved += 1
                depth = max(depth, -s)
                continue
            q = Point(p)
            if not site.contains(q) and site.exterior.distance(q) > 1e-6:
                depth = max(depth, site.exterior.distance(q))
                s_ = nearest_points(site.exterior, q)[0]
                W[i] = (s_.x, s_.y)
                moved += 1
    W0 = M.V[:, :2] + ins
    M.V[:, :2] = W - ins
    A = np.linalg.norm(np.cross(M.V[M.T[:, 1]] - M.V[M.T[:, 0]], M.V[M.T[:, 2]] - M.V[M.T[:, 0]]), axis=1) / 2
    flat = np.zeros(len(M.T), bool)
    flat[faces] = A[faces] < 1e-7
    # элементы, стоявшие за границей целиком (вдоль главного фасада), сплющиваются в плоскость по линии границы —
    # их нет на участке, они удаляются целиком
    gone = 0
    for c in np.unique(lab[faces]):
        fc = lab == c
        h0 = MultiPoint(W0[np.unique(M.T[fc])]).convex_hull
        h1 = MultiPoint(W[np.unique(M.T[fc])]).convex_hull
        if h0.area > 1e-6 and h1.area < 0.2 * h0.area:
            flat |= fc
            gone += 1
    M.keep(~flat)
    return moved, depth, int(flat.sum()), gone


def outside(M, ins, site):
    W = M.V[:, :2] + ins
    worst = 0.0
    sb = site.buffer(1e-5)
    for t in M.T:
        h = MultiPoint(W[t]).convex_hull
        if sb.contains(h):
            continue
        line = h.exterior if h.geom_type == 'Polygon' else h
        worst = max(worst, max(site.distance(line.interpolate(q, normalized=True)) for q in np.linspace(0, 1, 30)))
    return worst


def process(path, ins, site, ucx):
    f = fbxio.Fbx(path)
    log = []
    for name, (V, P, g, m) in ground_mesh.meshes(f).items():
        if name.startswith('UCX_'):
            continue
        M = Mesh(g)
        lab = components(M.T, len(M.V))
        W = M.V[:, :2] + ins
        area = np.zeros(lab.max() + 1)
        for k, t in enumerate(M.T):
            area[lab[k]] += abs(Polygon(W[t]).area)
        terr = int(area.argmax())
        faces_t = np.where(lab == terr)[0]
        if area[terr] > 500:                                   # в сетке есть тело рельефа
            is_item = lab != terr
            nt, ns, nn, rest, keep = rebuild_terrain(M, faces_t, ins, site)
            log.append('%s: тело рельефа — верх %d, стенки %d граней; заменено/добавлено %d; след за границей %.4f м²'
                       % (name, nt, ns, nn, rest))
            items = np.where(np.r_[is_item[keep], np.zeros(nn, bool)])[0]
        else:
            items = np.arange(len(M.T))
        if len(items):
            moved, depth, n_del, gone = snap_items(M, items, ins, site)
            log.append('%s: мелкие элементы — перенесено на границу вершин %d (были за ней до %.3f м), удалено '
                       'треугольников %d, из них элементов целиком за границей %d' % (name, moved, depth, n_del, gone))
        M.write()
        M2 = Mesh(g)
        log.append('%s: после — дальше всего за границей %.4f м, треугольников %d' % (name, outside(M2, ins, site), len(M2.T)))
    if ucx:
        stats, dev = rebuild_ground_ucx(f)
        worst = 0.0
        for name, (V, P, g, m) in ground_mesh.meshes(f).items():
            if name.startswith('UCX_'):
                W = V[:, :2] + ins
                worst = max(worst, max(site.distance(Point(p)) for p in W))
        log.append('коллизии пересобраны: %d блоков, отклонение верха %.4f м, вершины за границей до %.4f м'
                   % (len(stats), dev, worst))
    return f.dumps(), log


def main(territory, vpm_ground, npm, out):
    os.makedirs(out, exist_ok=True)
    site = shape(json.load(open(territory, encoding='utf-8'))['features'][0]['geometry'])
    base = os.path.splitext(os.path.basename(vpm_ground))[0]
    gj = json.loads(zipfile.ZipFile(vpm_ground).read(base + '.geojson').decode('utf-8'))
    ins = np.array([float(c) for c in gj['features'][0]['geometry']['coordinates']])
    tmp = os.path.join(out, '_tmp.fbx')
    for src, ucx in ((vpm_ground, True), (npm, False)):
        zin = zipfile.ZipFile(src)
        with zipfile.ZipFile(os.path.join(out, os.path.basename(src)), 'w', zipfile.ZIP_DEFLATED) as zo:
            for it in zin.infolist():
                data = zin.read(it.filename)
                if it.filename.endswith('_Ground.fbx'):
                    open(tmp, 'wb').write(data)
                    data, log = process(tmp, ins, site, ucx)
                    for s in log:
                        print('%s / %s' % (it.filename, s))
                zo.writestr(it, data)
    if os.path.exists(tmp):
        os.remove(tmp)


if __name__ == '__main__':
    main(*sys.argv[1:5])
