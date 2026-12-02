"""НПМ и ВПМ здания — в границах участка: свес кровли вдоль главного фасада срезается по границе (30.11.2026).

    python3 fix_vpm_boundary.py <Territory.geojson> <ВПМ здания.zip> <НПМ.zip> <папка вывода>

Главный фасад стоит на границе участка (ребро границы 16803,66; 15592,46 — 16823,86; 15601,95 в МСК-77), а свес
кровли (карниз) выходил за неё на 0,10–0,11 м — так же, как в ЦИМ АР (части кровли 427184, кнопка «Правки 30.11»).
Вершины сеток SM_…_Main и коллизий UCX_…, лежащие за этим ребром, проецируются на него: передняя грань карниза
отходит к границе, развёртка и материалы прежние. Нижние грани свеса при этом сплющиваются в линию — такие
треугольники (площадь меньше 0,1 мм²) удаляются вместе с их нормалями и развёрткой, рёбра (Edges) пересчитываются.
Коллизия, переставшая быть выпуклой, заменяется выпуклой оболочкой своих вершин. Точка вставки — из GeoJSON ВПМ;
у НПМ координаты вершин те же (смещение и поворот осей — в узле модели). Ступени главного входа в НПМ и ВПМ уже
внутри участка. Остальные файлы архивов — байт в байт.
"""
import io
import json
import os
import sys
import zipfile

import numpy as np
from shapely.geometry import Polygon, shape
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fbxio  # noqa: E402
import ground_mesh  # noqa: E402
from fix_vpm import edges, hull_mesh  # noqa: E402

EDGE = (np.array([16803.66, 15592.46]), np.array([16823.86, 15601.95]))


def drop_slivers(g, V, P, eps=1e-7):
    P = np.array(P)
    A = np.linalg.norm(np.cross(V[P[:, 1]] - V[P[:, 0]], V[P[:, 2]] - V[P[:, 0]]), axis=1) / 2
    keep = A >= eps
    if keep.all():
        return P, 0
    pv = np.repeat(keep, 3)
    pvi = []
    for q in P[keep]:
        pvi += [int(q[0]), int(q[1]), ~int(q[2])]
    g.one('PolygonVertexIndex').props[0].set(pvi)
    g.one('Edges').props[0].set(edges(pvi))
    ln = g.one('LayerElementNormal')
    nrm = np.array(ln.one('Normals').props[0].value).reshape(-1, 3)[pv]
    ln.one('Normals').props[0].set([float(c) for c in nrm.ravel()])
    nw = np.array(ln.one('NormalsW').props[0].value)[pv]
    ln.one('NormalsW').props[0].set([float(c) for c in nw])
    uvn = g.one('LayerElementUV')
    ui = np.array(uvn.one('UVIndex').props[0].value)[pv]
    uvn.one('UVIndex').props[0].set([int(c) for c in ui])
    assert len(pvi) == len(nrm) == len(ui)
    return P[keep], int((~keep).sum())


def clamp(path, ins, site):
    f = fbxio.Fbx(path)
    a, b = EDGE
    d = (b - a) / np.linalg.norm(b - a)
    n_in = np.array([-d[1], d[0]])
    L = np.linalg.norm(b - a)
    log = []
    for name, (V, P, g, m) in ground_mesh.meshes(f).items():
        if not (name.startswith('SM_') or name.startswith('UCX_')):
            continue
        W = V[:, :2] + ins
        s = (W - a) @ n_in
        t = (W - a) @ d
        # у восточного конца ребра (t до L + 1 м) граница уходит уступом наружу, и вершина угла свеса, стоящая
        # в уступе на 8 см южнее линии фасада, хоть и внутри участка, давала треугольник кровли через угол
        # границы (проверка заказчика 02.12.2026: «кровля выступает на 7–8 см»); она тоже ставится на линию
        out = (s < -1e-6) & (t > -0.5) & (t < L + 1.0)
        if not out.any():
            continue
        W2 = W.copy()
        W2[out] -= np.outer(s[out], n_in)
        V2 = V.copy()
        V2[:, :2] = W2 - ins
        if name.startswith('UCX_'):
            HV, tris, nrm = hull_mesh(V2)
            pvi = []
            for q in tris:
                pvi += [q[0], q[1], ~q[2]]
            g.one('Vertices').props[0].set([float(x) for x in HV.ravel()])
            g.one('PolygonVertexIndex').props[0].set(pvi)
            g.one('Edges').props[0].set(edges(pvi))
            ln = g.one('LayerElementNormal')
            ln.one('Normals').props[0].set([float(c) for nv in nrm for c in list(nv) * 3])
            ln.one('NormalsW').props[0].set([1.0] * len(pvi))
            W2 = HV[:, :2] + ins
            P = tris
        else:
            g.one('Vertices').props[0].set([float(x) for x in V2.ravel()])
            P, n_del = drop_slivers(g, V2, P)
            log.append('%s: удалено сплющенных треугольников %d' % (name, n_del))
        fp = unary_union([Polygon(W2[q]) for q in P if Polygon(W2[q]).area > 1e-9]).buffer(0)
        log.append('%s: вершин за границей %d (до %.3f м), после — за границей %.4f м²'
                   % (name, int(out.sum()), float(-s[out].min()), fp.difference(site).area))
    return f.dumps(), log


def main(territory, vpm, npm, out):
    os.makedirs(out, exist_ok=True)
    site = shape(json.load(open(territory, encoding='utf-8'))['features'][0]['geometry'])
    base = os.path.splitext(os.path.basename(vpm))[0]
    zv = zipfile.ZipFile(vpm)
    gj = json.loads(zv.read(base + '.geojson').decode('utf-8'))
    ins = np.array([float(c) for c in gj['features'][0]['geometry']['coordinates']])
    tmp = os.path.join(out, '_tmp.fbx')
    for src in (vpm, npm):
        zin = zipfile.ZipFile(src)
        with zipfile.ZipFile(os.path.join(out, os.path.basename(src)), 'w', zipfile.ZIP_DEFLATED) as zo:
            for it in zin.infolist():
                data = zin.read(it.filename)
                if it.filename.endswith('.fbx') and not it.filename.endswith('_Ground.fbx'):
                    open(tmp, 'wb').write(data)
                    data, log = clamp(tmp, ins, site)
                    for s in log:
                        print('%s / %s' % (it.filename, s))
                zo.writestr(it, data)
    if os.path.exists(tmp):
        os.remove(tmp)


if __name__ == '__main__':
    main(*sys.argv[1:5])
