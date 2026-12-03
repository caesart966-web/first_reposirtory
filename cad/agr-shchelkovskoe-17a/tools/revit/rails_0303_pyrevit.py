# -*- coding: utf-8 -*-
"""Ограждения служебной лестницы — поручень с изломом («Поручни 03.12»).

Запуск: pyRevit, в модели НН_К01_С01_АР_АГР.rvt после «Правок 02.12». Отчёт — rails0303_report.txt рядом со
скриптом. Повторный запуск безопасен. После него — сохранить и выгрузить IFC + TRM плагином «Строим просто».
Выгрузка 03.12.2026: у ограждений 431848 и 432382 прутья (поручень, второй поручень, нижний брус) — трубы
с вершинами только на концах, и сдвиг «Правок 02.12» оставил их прямыми от площадки у тротуара до верхней площадки,
а стойки поднялись по линии с изломом — верх стоек не доставал до поручня до 24 см. Теперь прутья поделены в точке
излома (x = −2080): над площадкой горизонтально, дальше вдоль ступеней (500/900), стойка входит в поручень
на 6,6 мм — как в модели 30.11. Геометрия — rails_0303.json (levels_0212.py, ограждения лестницы).
"""
import io
import json
import os

import clr
clr.AddReference('RevitAPI')
from System.Collections.Generic import List  # noqa: E402
from Autodesk.Revit.DB import (  # noqa: E402
    DirectShape, ElementId, FilteredElementCollector, Mesh, Options, Solid, TessellatedFace, TessellatedShapeBuilder,
    TessellatedShapeBuilderFallback, TessellatedShapeBuilderTarget, Transaction, XYZ)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = []
doc = __revit__.ActiveUIDocument.Document  # noqa: F821
MM = 1.0 / 304.8
X_KINK = -2080.0
with io.open(os.path.join(HERE, 'rails_0303.json'), encoding='utf-8') as _f:
    D = json.load(_f)


def log(*a):
    s = u' '.join(u'%s' % x for x in a)
    LOG.append(s)
    print(s)


def build(V, F):
    b = TessellatedShapeBuilder()
    b.OpenConnectedFaceSet(False)
    for f in F:
        b.AddFace(TessellatedFace(List[XYZ]([XYZ(V[i][0] * MM, V[i][1] * MM, V[i][2] * MM) for i in f]),
                                  ElementId.InvalidElementId))
    b.CloseConnectedFaceSet()
    b.Target = TessellatedShapeBuilderTarget.AnyGeometry
    b.Fallback = TessellatedShapeBuilderFallback.Mesh
    b.Build()
    return b.GetBuildResult().GetGeometricalObjects()


def verts(d):
    out = []
    for g in d.get_Geometry(Options()):
        if isinstance(g, Solid):
            for fc in g.Faces:
                out += list(fc.Triangulate().Vertices)
        elif isinstance(g, Mesh):
            out += list(g.Vertices)
    return out


def kinked(d):
    """Есть ли у элемента вершины в точке излома (до правки их нет: прутья с вершинами только на концах)."""
    return any(abs(v.X / MM - X_KINK) < 0.5 for v in verts(d))


def main():
    ds = dict((d.ApplicationDataId, d) for d in FilteredElementCollector(doc).OfClass(DirectShape).ToElements()
              if d.ApplicationId == u'agr17a')
    tr = Transaction(doc, u'Поручни 03.12')
    tr.Start()
    try:
        for r in D['rails']:
            d = ds.get(r['guid'])
            what = u'ограждение %s' % r['name'].split(':')[-1]
            if d is None:
                log(u'   ОШИБКА: нет элемента', r['guid'])
                continue
            if kinked(d):
                log(u'%s: поручень уже с изломом' % what)
                continue
            z = d.get_BoundingBox(None).Min.Z / MM
            if abs(z - r['zmin_new']) > 1.5:
                log(u'   ОШИБКА: %s — низ на %.1f мм, ожидалось %.1f (сначала «Правки 02.12»); не меняю'
                    % (what, z, r['zmin_new']))
                continue
            d.SetShape(build(r['verts'], r['faces']))
            doc.Regenerate()
            log(u'%s: поручень с изломом над площадкой, стойки входят в поручень; излом в модели — %s'
                % (what, u'есть' if kinked(d) else u'НЕТ'))
        tr.Commit()
        log(u'ГОТОВО. Сохранить (Ctrl+S) и выгрузить IFC + TRM плагином «Строим просто»')
    except Exception as ex:
        if tr.HasStarted() and not tr.HasEnded():
            tr.RollBack()
        log(u'ОСТАНОВЛЕНО, изменения отменены:', ex)


main()
with io.open(os.path.join(HERE, 'rails0303_report.txt'), 'w', encoding='utf-8') as f:
    f.write(u'\n'.join(LOG))
