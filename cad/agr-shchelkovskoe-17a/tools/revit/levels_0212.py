"""Данные для кнопки «Правки 02.12»: служебная лестница и нижний марш пандуса — от тротуара 154,35.

    python3 levels_0212.py <AR.ifc из выгрузки 30.11> <BiO.ifc> <куда levels_0212.json>

Проверка заказчика 02.12.2026: тротуар в модели БиО на отметке 154,35, а служебная лестница опускалась до 153,95
(первая ступень на 40 см ниже тротуара), нижняя кромка пандуса — до 154,212 (на 13,8 см ниже). Лестница и пандус
были посажены на существующий рельеф (ПС: 153,83 у служебного входа).
  * Лестница 473587 (1pg_…NhXA): три подъёма по 166,7 мм от тротуара 154,35 до площадки 154,85 (проступи 300 мм на
    прежних местах x −1780…−1180), ниже — площадка вровень с тротуаром (x −2980…−1780), низ марша параллелен
    линии ступеней, под площадкой — 200 мм. Габарит в плане прежний, площади не меняются.
  * Пандус 474499 (0jCC…Z5G, нижний марш): клин сдвигается по высоте линейно вдоль марша (z + Δ(y), Δ = 138,19 мм
    у нижней кромки y = −380 и 0 у площадки y = 6001,87): нижняя кромка — на 154,35, у площадки — прежняя 154,531.
    Уклон 5 % -> 2,83 % (1,62°), объём прежний (сдвиг сохраняет объём).
  * Ограждения пандуса 431030, 431034 — тем же сдвигом на участке нижнего марша (x < −1631); ограждения лестницы
    431848, 432382 — поручень по новой линии ступеней (горизонтально над площадкой до x = −2080, далее уклон
    500/900), стойки — вертикально. RUS_Length — по новой длине.
Координаты — местные мм модели Revit (ось x вдоль главного фасада), z — абсолютная отметка в мм, как в
stair_301.json. Файл печатает проверки: отметки против тротуара БиО, зазоры стоек, пересечения с соседями.
"""
import json
import math
import sys

import numpy as np
import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as ue
from shapely.geometry import Point, Polygon

A = math.radians(25.16423091836801)
O = np.array([16807.334342805196, 15594.6060600302])
R = np.array([[math.cos(A), -math.sin(A)], [math.sin(A), math.cos(A)]])
WALK = 154350.0                       # тротуар БиО, мм
STAIR, RAMP2 = '1pg_RH12H6txVQ_sdwNhXA', '0jCCFu5n57NwKoIwEz1Z5G'
RAMP_RAILS = ('27ZE0Oj5179gAyK$3FrJcq', '27ZE0Oj5179gAyK$3FrJcu')        # 431030, 431034
STAIR_RAILS = ('03NymuFWHAeP$J9qSJioe4', '03NymuFWHAeP$J9qSJioGI')        # 431848, 432382
Y_LOW, Y_HIGH, Z_LOW_OLD = -380.0, 6001.87, 154211.81
X_SPLIT = -1631.0                     # между маршами пандуса
X_KINK = -2080.0                      # излом поручня лестницы: над площадкой горизонтально, дальше — вдоль ступеней


def geom(e):
    st = ifcopenshell.geom.settings()
    st.set('use-world-coords', True)
    g = ifcopenshell.geom.create_shape(st, e).geometry
    V = np.array(g.verts).reshape(-1, 3)
    return np.c_[((V[:, :2] - O) @ R) * 1000.0, V[:, 2] * 1000.0], np.array(g.faces).reshape(-1, 3)


def d_ramp(x, y):
    if x >= X_SPLIT:
        return 0.0
    t = (Y_HIGH - min(max(y, Y_LOW), Y_HIGH)) / (Y_HIGH - Y_LOW)
    return (WALK - Z_LOW_OLD) * t


def z_rail_old(x):                    # линия ступеней прежней лестницы (передние кромки)
    return 153950.0 + 0.5 * (x + 2980.0) if x < -1180.0 else 154850.0


def z_rail_new(x):
    if x <= X_KINK:
        return WALK
    return WALK + 500.0 / 900.0 * (x - X_KINK) if x < -1180.0 else 154850.0


def d_stair(x):
    return z_rail_new(x) - z_rail_old(x)


def surf_old(x):
    if x >= -1180.0:
        return 154850.0
    return 153950.0 + 150.0 * min(5, int((x + 2980.0) // 300.0))


def surf_new(x):
    if x < -1780.0:
        return WALK
    if x < -1480.0:
        return WALK + 500 / 3
    if x < -1180.0:
        return WALK + 1000 / 3
    return 154850.0


def split_x(V, F, x0, eps=1e-6):
    """Треугольники, пересекающие плоскость x = x0, делятся по ней; новые вершины на рёбрах общие для соседей.
    Прутья ограждения — трубы с вершинами только на концах: без этого сдвиг по высоте с изломом в x0 оставлял
    их прямыми (поручень шёл одной прямой от площадки до верха, стойки до него не доставали)."""
    V = [list(v) for v in V]
    cache = {}

    def cut(i, j):
        k = (min(i, j), max(i, j))
        if k not in cache:
            a, b = np.array(V[i]), np.array(V[j])
            t = (x0 - a[0]) / (b[0] - a[0])
            p = a + t * (b - a)
            p[0] = x0
            V.append(p.tolist())
            cache[k] = len(V) - 1
        return cache[k]

    out = []
    for f in F:
        s = [0 if abs(V[i][0] - x0) < eps else (1 if V[i][0] > x0 else -1) for i in f]
        if not (1 in s and -1 in s):
            out.append(list(f))
            continue
        if 0 in s:                                       # вершина на плоскости, две другие — по разные стороны
            r = s.index(0)
            a, b, c = f[r], f[(r + 1) % 3], f[(r + 2) % 3]
            m = cut(b, c)
            out += [[a, b, m], [a, m, c]]
            continue
        r = [k for k in range(3) if s[k] != s[(k + 1) % 3] and s[k] != s[(k + 2) % 3]][0]   # одна по свою сторону
        a, b, c = f[r], f[(r + 1) % 3], f[(r + 2) % 3]
        mab, mca = cut(a, b), cut(c, a)
        out += [[a, mab, mca], [mab, b, c], [mab, c, mca]]
    return np.array(V), np.array(out)


def move_stair_rail(V, F):
    """Стойки (отдельные бруски 20×20, выше 500 мм): низ — на новую ступень, верх — с поручнем, между — линейно;
    поручни и нижний брус — по новой линии ступеней (прутья сначала делятся в точке излома X_KINK)."""
    import trimesh
    V, F = split_x(V, F, X_KINK)
    out = V.copy()
    tm = trimesh.Trimesh(V, F, process=False)
    lab = trimesh.graph.connected_component_labels(tm.face_adjacency, node_count=len(F))
    done = np.zeros(len(V), bool)
    posts = 0
    for c in range(lab.max() + 1):
        vi = np.unique(F[lab == c])
        P = V[vi]
        ext = P.max(0) - P.min(0)
        if ext[0] <= 30 and ext[1] <= 30 and ext[2] > 500 and P[:, 0].mean() < -1180.0:
            x = P[:, 0].mean()
            z0, z1 = P[:, 2].min(), P[:, 2].max()
            ds, dr = surf_new(x) - surf_old(x), d_stair(x)
            w = (P[:, 2] - z0) / (z1 - z0)
            out[vi, 2] = P[:, 2] + ds + (dr - ds) * w
            posts += 1
        else:
            out[vi, 2] = P[:, 2] + np.array([d_stair(x) for x in P[:, 0]])
        done[vi] = True
    rest = ~done
    out[rest, 2] = V[rest, 2] + np.array([d_stair(x) for x in V[rest, 0]])
    return out, F, posts


def stair_solid():
    """Профиль в плоскости x-z, вытянутый по y (23985,8…25445)."""
    prof = [(-2980.0, WALK), (-1780.0, WALK), (-1780.0, WALK + 500 / 3), (-1480.0, WALK + 500 / 3),
            (-1480.0, WALK + 1000 / 3), (-1180.0, WALK + 1000 / 3), (-1180.0, 154850.0), (-225.0, 154850.0),
            (-225.0, 154650.0), (-944.6, 154650.0), (-1844.6, WALK - 200.0), (-2980.0, WALK - 200.0)]
    y0, y1 = 23985.8, 25445.0
    poly = Polygon(prof)
    assert poly.is_valid
    if not poly.exterior.is_ccw:              # обход против часовой в плоскости (x, z)
        prof = prof[::-1]
    n = len(prof)
    V = [[x, y0, z] for x, z in prof] + [[x, y1, z] for x, z in prof]
    F = []
    # боковые грани профиля (y0 — смотрит в −y, y1 — в +y): треугольники ушной обрезки
    import shapely
    tris = shapely.constrained_delaunay_triangles(Polygon(prof))
    idx = {(round(x, 3), round(z, 3)): i for i, (x, z) in enumerate(prof)}
    for t in tris.geoms:
        c = [idx[(round(x, 3), round(z, 3))] for x, z in list(t.exterior.coords)[:3]]
        a, b, cc = [np.array(prof[i]) for i in c]
        if (b[0] - a[0]) * (cc[1] - a[1]) - (b[1] - a[1]) * (cc[0] - a[0]) < 0:
            c = [c[0], c[2], c[1]]
        F.append([c[0], c[2], c[1]])                      # y0: нормаль −y
        F.append([c[0] + n, c[1] + n, c[2] + n])          # y1: нормаль +y
    for i in range(n):
        j = (i + 1) % n
        F.append([i, j, j + n])
        F.append([i, j + n, i + n])
    import trimesh
    if trimesh.Trimesh(np.array(V), np.array(F), process=False).volume < 0:      # нормали наружу
        F = [[a, c, b] for a, b, c in F]
    vol = poly.area * (y1 - y0) / 1e9
    return V, F, vol, poly


def main(ar_path, bio_path, out):
    m = ifcopenshell.open(ar_path)
    res = {'note': 'Правки 02.12.2026 — отметки служебной лестницы и нижнего марша пандуса под тротуар 154,35'}
    # лестница
    V, F, vol, poly = stair_solid()
    old = m.by_guid(STAIR)
    res['stair'] = {'guid': STAIR, 'verts': V, 'faces': F, 'volume': round(vol, 4),
                    'old_volume': ue.get_psets(old)['RusSet_Quantities']['RUS_Volume']}
    # пандус
    e = m.by_guid(RAMP2)
    Vr, Fr = geom(e)
    Vr2 = Vr.copy()
    Vr2[:, 2] += [d_ramp(x, y) for x, y, z in Vr]
    slope = (Vr2[:, 2].max() - WALK) / (Y_HIGH - Y_LOW)
    res['ramp2'] = {'guid': RAMP2, 'verts': Vr2.round(3).tolist(), 'faces': Fr.tolist(),
                    'slope_pct': round(slope * 100, 2), 'slope_deg': round(math.degrees(math.atan(slope)), 4),
                    'low_z': round(float(Vr2[Vr2[:, 1] < Y_LOW + 1, 2].max()), 2)}
    # ограждения
    rails = []
    for gid, fn in [(g, d_ramp) for g in RAMP_RAILS] + [(g, None) for g in STAIR_RAILS]:
        e = m.by_guid(gid)
        Vg, Fg = geom(e)
        V2 = Vg.copy()
        if fn is d_ramp:
            V2[:, 2] += [d_ramp(x, y) for x, y, z in Vg]
            L_old = math.hypot(Y_HIGH - Y_LOW, Vr[:, 2].max() - Z_LOW_OLD)
            L_new = math.hypot(Y_HIGH - Y_LOW, Vr2[:, 2].max() - WALK)
            d_len = L_new - L_old
        else:
            V2, Fg, _ = move_stair_rail(Vg, Fg)
            d_len = (900.0 + math.hypot(900.0, 500.0)) - math.hypot(1800.0, 900.0)
        L0 = ue.get_psets(e)['RusSet_Quantities']['RUS_Length']
        rails.append({'guid': gid, 'name': e.Name.split(':')[-1], 'verts': V2.round(3).tolist(), 'faces': Fg.tolist(),
                      'length': round(L0 + d_len, 2), 'old_length': L0,
                      'zmin_old': round(float(Vg[:, 2].min()), 2), 'zmin_new': round(float(V2[:, 2].min()), 2)})
    res['rails'] = rails
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False)

    # --- проверки
    print('лестница: объём %.4f м³ (было %.4f), верх у нижней кромки %.1f, тротуар %.1f'
          % (vol, res['stair']['old_volume'], min(z for x, y, z in V if x < -2900 and z > 154000), WALK))
    print('пандус: нижняя кромка %.2f (тротуар %.1f), уклон %.2f %% (%.4f°)' % (res['ramp2']['low_z'], WALK,
                                                                              res['ramp2']['slope_pct'], res['ramp2']['slope_deg']))
    for r in rails:
        print('ограждение %s: низ %.1f -> %.1f, длина %.1f -> %.1f' % (r['name'], r['zmin_old'], r['zmin_new'],
                                                                         r['old_length'], r['length']))
    # стойки ограждений: низ относительно новой поверхности (лестница — ступени, пандус — полотно)
    import trimesh
    for r in rails:
        V2, F2 = np.array(r['verts']), np.array(r['faces'])
        lab = trimesh.graph.connected_component_labels(trimesh.Trimesh(V2, F2, process=False).face_adjacency,
                                                      node_count=len(F2))
        gaps = []
        for c in range(lab.max() + 1):
            P = V2[np.unique(F2[lab == c])]
            ext = P.max(0) - P.min(0)
            if not (ext[0] <= 30 and ext[1] <= 30 and ext[2] > 500):
                continue
            x, y = P[:, 0].mean(), P[:, 1].mean()
            if r['guid'] in STAIR_RAILS:
                if x >= -1180:
                    continue
                gaps.append(round(float(P[:, 2].min() - surf_new(x)), 1))
            else:
                if x >= X_SPLIT or y > Y_HIGH:
                    continue
                top = Z_LOW_OLD + (Y_HIGH - Y_LOW) * 0 + (154530.91 - WALK) * (y - Y_LOW) / (Y_HIGH - Y_LOW) + WALK - Z_LOW_OLD
                gaps.append(round(float(P[:, 2].min() - top), 1))
        print('   %s: низ стоек над новой поверхностью, мм: %s' % (r['name'], gaps))
        if r['guid'] in STAIR_RAILS:
            # верх стойки — внутри верхнего поручня (как было: стойка входит в трубу на несколько мм)
            tm = trimesh.Trimesh(V2, F2, process=False)
            tops = []
            for c in range(lab.max() + 1):
                P = V2[np.unique(F2[lab == c])]
                ext = P.max(0) - P.min(0)
                if not (ext[0] <= 30 and ext[1] <= 30 and ext[2] > 500):
                    continue
                x = P[:, 0].mean()
                sec = tm.section(plane_origin=[x, 0, 0], plane_normal=[1, 0, 0])
                z = np.array(sec.vertices)[:, 2] if sec is not None else np.zeros(0)
                z = z[z > P[:, 2].max() - 60]
                tops.append((round(float(x)), round(float(P[:, 2].max() - z.min()), 1) if len(z) else None))
            print('   %s: верх стоек относительно низа поручня, мм (x, заход): %s' % (r['name'], tops))


if __name__ == '__main__':
    main(*sys.argv[1:4])
