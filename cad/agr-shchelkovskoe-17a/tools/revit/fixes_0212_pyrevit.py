# -*- coding: utf-8 -*-
"""Отметки служебной лестницы и нижнего марша пандуса — от тротуара 154,35 («Правки 02.12»).

Запуск: pyRevit, в модели НН_К01_С01_АР_АГР.rvt (после «Правок 30.11»). Отчёт — fixes0212_report.txt рядом со
скриптом. Повторный запуск безопасен. После него — сохранить и выгрузить IFC + TRM плагином «Строим просто».
Проверка заказчика 02.12.2026: тротуар (модель БиО) на 154,35, а служебная лестница опускалась до 153,95 (первая
ступень на 40 см ниже тротуара), нижняя кромка пандуса — до 154,212 (на 13,8 см ниже).
  1. Лестница 473587: три подъёма по 166,7 мм от тротуара 154,35 до площадки 154,85, ниже — площадка вровень
     с тротуаром; габарит в плане прежний. RUS_Volume — по новой геометрии.
  2. Пандус 474499 (нижний марш): нижняя кромка на 154,35, у площадки прежние 154,531; уклон 2,83 % (1,62°) —
     RUS_Slope и Slope (Pset_RampFlightCommon). Объём прежний.
  3. Ограждения 431030, 431034 (пандус) и 431848, 432382 (лестница) — по новым отметкам, стойки на полотне
     и ступенях; RUS_Length — по новой длине.
Геометрия — levels_0212.json (levels_0212.py: проверены замкнутость, объёмы, пересечения с соседями — нет).
"""
import io
import json
import os

import clr
clr.AddReference('RevitAPI')
from System.Collections.Generic import List  # noqa: E402
from Autodesk.Revit.DB import (  # noqa: E402
    DirectShape, ElementId, FailureProcessingResult, FailureSeverity, FilteredElementCollector,
    IFailuresPreprocessor, Mesh, Options, Solid, TessellatedFace, TessellatedShapeBuilder,
    TessellatedShapeBuilderFallback, TessellatedShapeBuilderTarget, Transaction, XYZ)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = []
doc = __revit__.ActiveUIDocument.Document  # noqa: F821
MM = 1.0 / 304.8
with io.open(os.path.join(HERE, 'levels_0212.json'), encoding='utf-8') as _f:
    D = json.load(_f)


class QuietWarnings(IFailuresPreprocessor):
    def PreprocessFailures(self, fa):
        for f in fa.GetFailureMessages():
            if f.GetSeverity() == FailureSeverity.Warning:
                LOG.append(u'   предупреждение Revit: %s' % f.GetDescriptionText())
                fa.DeleteWarning(f)
        return FailureProcessingResult.Continue


def log(*a):
    s = u' '.join(u'%s' % x for x in a)
    LOG.append(s)
    print(s)


def ds_map():
    return dict((d.ApplicationDataId, d) for d in FilteredElementCollector(doc).OfClass(DirectShape).ToElements()
                if d.ApplicationId == u'agr17a')


def build(V, F, closed):
    b = TessellatedShapeBuilder()
    b.OpenConnectedFaceSet(closed)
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


def volume(d):
    return sum(g.Volume for g in d.get_Geometry(Options()) if isinstance(g, Solid)) / (MM ** 3) / 1e9


def setp(el, name, v):
    p = el.LookupParameter(name)
    if p is not None and not p.IsReadOnly:
        p.Set(float(v))
        return True
    return False


def stair(ds):
    s = D['stair']
    d = ds.get(s['guid'])
    if d is None:
        log(u'   ОШИБКА: нет лестницы 473587')
        return
    if abs(volume(d) - s['volume']) < 0.003:
        log(u'1. лестница 473587: уже от тротуара 154,35')
        return
    d.SetShape(build(s['verts'], s['faces'], True))
    setp(d, u'RUS_Volume', s['volume'])
    doc.Regenerate()
    low = min(v.Z for v in verts(d) if v.X / MM < -2900.0 and v.Z / MM > 154200.0) / MM
    log(u'1. лестница 473587: три подъёма от тротуара, верх у начала %.1f мм, объём %.4f м³ (в модели %.4f)'
        % (low, s['volume'], volume(d)))


def ramp(ds):
    r = D['ramp2']
    d = ds.get(r['guid'])
    if d is None:
        log(u'   ОШИБКА: нет пандуса 474499')
        return
    low = max(v.Z for v in verts(d) if v.Y / MM < -370.0) / MM
    if abs(low - r['low_z']) < 1.0:
        log(u'2. пандус 474499: нижняя кромка уже на %.1f' % low)
    else:
        d.SetShape(build(r['verts'], r['faces'], True))
        doc.Regenerate()
        low = max(v.Z for v in verts(d) if v.Y / MM < -370.0) / MM
        log(u'2. пандус 474499: нижняя кромка %.1f мм (тротуар 154350), объём %.4f м³' % (low, volume(d)))
    a = setp(d, u'RUS_Slope', r['slope_pct'])
    b = setp(d, u'Slope', r['slope_deg'])
    log(u'   уклон: RUS_Slope %s %%%s, Slope %s°%s' % (r['slope_pct'], u'' if a else u' — НЕ ЗАПИСАН',
                                                       r['slope_deg'], u'' if b else u' — НЕ ЗАПИСАН'))


def rails(ds):
    for r in D['rails']:
        d = ds.get(r['guid'])
        what = u'ограждение %s' % r['name'].split(':')[-1]
        if d is None:
            log(u'   ОШИБКА: нет элемента', r['guid'])
            continue
        z = d.get_BoundingBox(None).Min.Z / MM
        if abs(z - r['zmin_new']) < 1.5:
            log(u'3. %s: уже по новым отметкам' % what)
        elif abs(z - r['zmin_old']) < 1.5:
            d.SetShape(build(r['verts'], r['faces'], False))
            doc.Regenerate()
            log(u'3. %s: низ %.1f -> %.1f мм' % (what, z, d.get_BoundingBox(None).Min.Z / MM))
        else:
            log(u'   ОШИБКА: %s — низ на %.1f мм, ожидалось %.1f; не меняю' % (what, z, r['zmin_old']))
            continue
        setp(d, u'RUS_Length', r['length'])


def main():
    tr = Transaction(doc, u'Правки 02.12')
    o = tr.GetFailureHandlingOptions()
    o.SetFailuresPreprocessor(QuietWarnings())
    tr.SetFailureHandlingOptions(o)
    tr.Start()
    try:
        ds = ds_map()
        stair(ds)
        ramp(ds)
        rails(ds)
        tr.Commit()
        log(u'ГОТОВО. Сохранить (Ctrl+S) и выгрузить IFC + TRM плагином «Строим просто»')
    except Exception as ex:
        if tr.HasStarted() and not tr.HasEnded():
            tr.RollBack()
        log(u'ОСТАНОВЛЕНО, изменения отменены:', ex)
    with io.open(os.path.join(HERE, 'fixes0212_report.txt'), 'w', encoding='utf-8') as f:
        f.write(u'\n'.join(LOG))


main()
