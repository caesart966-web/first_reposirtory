# -*- coding: utf-8 -*-
"""Кусок кровли над главным фасадом — обратно на место («Кровля на место»).

Запуск: pyRevit, в модели НН_К01_С01_АР_АГР.rvt. Отчёт — roof_back_report.txt рядом со скриптом. Повторный запуск
безопасен. После него — сохранить и выгрузить IFC + TRM плагином «Строим просто».
Выгрузка 03.12.2026: элемент кровли 427184 (DirectShape, IFC 3kaKj1Nn5ALf$F9C$IrfcU — полоса 1620 × 28710 мм над
главным фасадом) оказался сдвинут на (+3580,11; +3580,11; −3712,90) мм — внутрь здания, на 155,587 вместо 159,300.
Форма прежняя, сдвиг чистый (случайное перетаскивание). Остальные 141 элемент совпадают с выгрузкой 30.11.
Кнопка сдвигает элемент так, чтобы его вершины снова встали на место по выгрузке 30.11, и сверяет все 12 вершин.
"""
import io
import os

import clr
clr.AddReference('RevitAPI')
from Autodesk.Revit.DB import (  # noqa: E402
    DirectShape, ElementTransformUtils, FilteredElementCollector, Mesh, Options, Solid, Transaction, XYZ)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = []
doc = __revit__.ActiveUIDocument.Document  # noqa: F821
MM = 1.0 / 304.8
GUID = u'3kaKj1Nn5ALf$F9C$IrfcU'
# вершины по выгрузке 30.11 (мм, внутренние координаты модели)
REF = [(-2000.0, -380.0, z) for z in (159300.007, 159499.995, 159530.002, 159539.992)] + \
      [(-2000.0, 28330.001, z) for z in (159300.007, 159499.995, 159530.002, 159539.992)] + \
      [(-380.0, 2119.5, z) for z in (159470.006, 159669.993, 159700.001, 159709.991)]
SIZE = (1620.0, 28710.001, 409.984)


def log(*a):
    s = u' '.join(u'%s' % x for x in a)
    LOG.append(s)
    print(s)


def verts(d):
    out = []
    for g in d.get_Geometry(Options()):
        if isinstance(g, Solid):
            for fc in g.Faces:
                out += [(v.X / MM, v.Y / MM, v.Z / MM) for v in fc.Triangulate().Vertices]
        elif isinstance(g, Mesh):
            out += [(v.X / MM, v.Y / MM, v.Z / MM) for v in g.Vertices]
    return out


def lo(P):
    return [min(p[i] for p in P) for i in range(3)]


def hi(P):
    return [max(p[i] for p in P) for i in range(3)]


def worst(P):
    """Наибольшее расстояние от вершины эталона до ближайшей вершины элемента, мм."""
    return max(min(max(abs(p[i] - r[i]) for i in range(3)) for p in P) for r in REF)


def main():
    found = [d for d in FilteredElementCollector(doc).OfClass(DirectShape).ToElements()
             if d.ApplicationId == u'agr17a' and d.ApplicationDataId == GUID]
    if len(found) != 1:
        log(u'ОШИБКА: элемент кровли %s найден %d раз(а), ничего не меняю' % (GUID, len(found)))
        return
    d = found[0]
    P = verts(d)
    cur = lo(P)
    size = [hi(P)[i] - cur[i] for i in range(3)]
    log(u'кровля 427184 (элемент %s): низ сейчас %.1f, %.1f, %.1f мм' % (d.Id.IntegerValue, cur[0], cur[1], cur[2]))
    if worst(P) < 1.0:
        log(u'уже на месте (расхождение %.2f мм)' % worst(P))
        log(u'ГОТОВО. Сохранить (Ctrl+S) и выгрузить IFC + TRM плагином «Строим просто»')
        return
    if max(abs(size[i] - SIZE[i]) for i in range(3)) > 1.0:
        log(u'ОШИБКА: размеры %.1f × %.1f × %.1f мм, ожидалось %.1f × %.1f × %.1f — форма изменилась, не меняю'
            % tuple(size + list(SIZE)))
        return
    dv = [lo(REF)[i] - cur[i] for i in range(3)]
    tr = Transaction(doc, u'Кровля на место')
    tr.Start()
    try:
        pinned = d.Pinned
        if pinned:
            d.Pinned = False
        ElementTransformUtils.MoveElement(doc, d.Id, XYZ(dv[0] * MM, dv[1] * MM, dv[2] * MM))
        if pinned:
            d.Pinned = True
        doc.Regenerate()
        w = worst(verts(d))
        if w > 1.0:
            tr.RollBack()
            log(u'ОСТАНОВЛЕНО: после сдвига вершины расходятся с местом на %.1f мм, изменения отменены' % w)
            return
        tr.Commit()
        log(u'сдвинута на %.1f, %.1f, %.1f мм; все 12 вершин на месте (расхождение %.2f мм)' % (dv[0], dv[1], dv[2], w))
        log(u'ГОТОВО. Сохранить (Ctrl+S) и выгрузить IFC + TRM плагином «Строим просто»')
    except Exception as ex:
        if tr.HasStarted() and not tr.HasEnded():
            tr.RollBack()
        log(u'ОСТАНОВЛЕНО, изменения отменены:', ex)


main()
with io.open(os.path.join(HERE, 'roof_back_report.txt'), 'w', encoding='utf-8') as f:
    f.write(u'\n'.join(LOG))
