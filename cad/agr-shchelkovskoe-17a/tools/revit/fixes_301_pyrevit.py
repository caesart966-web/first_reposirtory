# -*- coding: utf-8 -*-
"""Правки модели АР по проверке ЦИМ и справке заказчика 28.11.2026 — одной кнопкой («Правки 30.11»).

Запуск: pyRevit, в модели НН_К01_С01_АР_АГР.rvt. Отчёт — fixes301_report.txt рядом со скриптом. Повторный запуск
безопасен (сделанное пропускается). После него — сохранить и выгрузить IFC + TRM плагином «Строим просто», как 27.11.
  1. Планы этажей: «Дисциплина» — Архитектура, «Подраздел» — «АР». Проверка ЦИМ (входной контроль, «Проверка на
     привязку планов к уровням») пишет «…или отсутствует дисциплина»; названия уровней при этом точно по требованиям
     Москвы к ЦИМ (ч. 1, примеры «С01_1_этаж_основной», «С01_крыша_дополнительный»), а у плана в TRM поле раздела
     пустое («  - План этажа - С01_1_этаж_основной»). Параметра «Подраздел» нет в проекте без шаблона — он
     добавляется общим параметром из Views_params.txt.
  2. Ось «З» -> «И»: буквы З, Й, О, Х, Ц, Ч, Щ, Ъ, Ы, Ь для осей не применяют (ГОСТ 21.101), в буклете и DWG — «И».
  3. RUS_Volume 13 частей кровли (исходный элемент 427184): у каждой стоял объём всей кровли 19,266 м³ (сумма 250 м³),
     ставится объём своей части по геометрии (сумма 19,145 м³).
  4. Стена 423961 удаляется: она целиком внутри стены 410006 того же типа (пересечение 0,783 м³ = весь её объём 0,781).
  5. Лестница главного входа (474062, две ступени 3,31 × 0,60 м) целиком стояла за границей участка: фасад здания
     идёт по границе (в осях модели — линия y = −380). Ступени утапливаются в крыльцо: сдвиг на 600 мм внутрь (+y)
     и сужение до 3,02 м (x 400…3420) — между угловой колонной 454991 (зазор 100 мм) и облицовкой входа 410494.
     Ограждения ступеней 429161, 429157 встают на их концы (x 400…465 и 3350…3415). Пять слоёв крыльца (фундаментная
     плита 412501, подготовка 412726, утеплитель 412843, стяжка 412905, керамогранит 413010) получают вырез
     x 399,9…3420, y −380…220. Ограждение пандуса 431030 выходило за границу на 25,5 мм — сдвиг на 30 мм внутрь
     и на 2 мм вверх (уклон пандуса 5 %). Геометрия и сдвиги — stair_301.json (проверены на IFC: за границей 0,
     пересечений с соседними элементами нет).
  6. Зона «Общая площадь»: часть у входа (29,59 м²) включала проекцию лестницы за границей (1,99 м²) — её контур
     срезается по линии y = −379 (как остальная часть контура), площадь зоны 519,28 -> 517,29 м². RUS_Area,
     RUS_Height, RUS_Volume площадей пересчитываются.
  7. Свес кровли вдоль главного фасада выходил за границу на 100 мм: три полосы свеса целиком за границей
     (части 427184 …CV, …Cx, …Cd) удаляются, у двух частей (…CR, …C$) вершины за границей переносятся на неё
     (y = −380), RUS_Volume — по новой геометрии. Так же срезан свес в НПМ и ВПМ (fix_vpm_boundary.py).
"""
import io
import json
import os

import clr
clr.AddReference('RevitAPI')
from System.Collections.Generic import List  # noqa: E402
from Autodesk.Revit.DB import (  # noqa: E402
    BuiltInCategory, BuiltInParameter, CategorySet, CurveLoop, DirectShape, ElementId, ElementTransformUtils,
    FailureProcessingResult, FailureSeverity, FilteredElementCollector, IFailuresPreprocessor, GeometryCreationUtilities, GeometryObject, Grid, Level, Line, Mesh, Options, Plane,
    SketchPlane, Solid, StorageType, TessellatedFace, TessellatedShapeBuilder, TessellatedShapeBuilderFallback,
    TessellatedShapeBuilderTarget, Transaction, ViewPlan, ViewType, XYZ)

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = []
doc = __revit__.ActiveUIDocument.Document  # noqa: F821
SUB = u'АР'
AXES = {u'З': u'И'}
DUP_WALL = u'1irTgMiGz4w89bdAsGkiBf'          # стена 423961, целиком внутри 410006
MM = 1.0 / 304.8
with io.open(os.path.join(HERE, 'stair_301.json'), encoding='utf-8') as _f:
    STAIR = json.load(_f)
ZONE_OLD = [((109.9, -379.0), (109.9, -980.0)), ((109.9, -980.0), (3420.0, -980.0)), ((3420.0, -980.0), (3419.0, 316.0))]
ZONE_NEW = [((109.9, -379.0), (3419.536, -379.0)), ((3419.536, -379.0), (3419.0, 316.0))]
ROOF_VOL = {                                   # м³, по геометрии частей (IfcOpenShell, выгрузка 27.11.2026)
    u'3kaKj1Nn5ALf$F9CVIrfcU': 0.176, u'3kaKj1Nn5ALf$F9CRIrfcU': 1.671, u'3kaKj1Nn5ALf$F9C7IrfcU': 1.140,
    u'3kaKj1Nn5ALf$F9C3IrfcU': 5.072, u'3kaKj1Nn5ALf$F9CFIrfcU': 0.224, u'3kaKj1Nn5ALf$F9CBIrfcU': 1.668,
    u'3kaKj1Nn5ALf$F9CtIrfcU': 0.988, u'3kaKj1Nn5ALf$F9CpIrfcU': 2.095, u'3kaKj1Nn5ALf$F9C$IrfcU': 5.600,
    u'3kaKj1Nn5ALf$F9CxIrfcU': 0.066, u'3kaKj1Nn5ALf$F9CdIrfcU': 0.176, u'3kaKj1Nn5ALf$F9CZIrfcU': 0.024,
    u'3kaKj1Nn5ALf$F9ClIrfcU': 0.245}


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


def bind_subdiscipline():
    """Общий параметр «Подраздел» (текст) для категории «Виды», если в проекте его нет."""
    probe = [v for v in FilteredElementCollector(doc).OfClass(ViewPlan) if not v.IsTemplate]
    if probe and (probe[0].LookupParameter(u'Подраздел') or probe[0].LookupParameter(u'Sub-Discipline')):
        return u'уже есть в проекте'
    app = __revit__.Application  # noqa: F821
    old = app.SharedParametersFilename
    app.SharedParametersFilename = os.path.join(HERE, 'Views_params.txt')
    try:
        sp = app.OpenSharedParameterFile()
        cats = CategorySet()
        cats.Insert(doc.Settings.Categories.get_Item(BuiltInCategory.OST_Views))
        binding = app.Create.NewInstanceBinding(cats)
        try:
            from Autodesk.Revit.DB import GroupTypeId
            grp = GroupTypeId.IdentityData
        except Exception:
            from Autodesk.Revit.DB import BuiltInParameterGroup
            grp = BuiltInParameterGroup.PG_IDENTITY_DATA
        for g in sp.Groups:
            for d in g.Definitions:
                if not doc.ParameterBindings.Contains(d):
                    doc.ParameterBindings.Insert(d, binding, grp)
    finally:
        app.SharedParametersFilename = old or u''
    doc.Regenerate()
    return u'добавлен общим параметром'


def views():
    log(u'1. Планы: «Подраздел» —', bind_subdiscipline())
    for v in FilteredElementCollector(doc).OfClass(ViewPlan):
        if v.IsTemplate or v.ViewType not in (ViewType.FloorPlan, ViewType.CeilingPlan):
            continue
        d = v.get_Parameter(BuiltInParameter.VIEW_DISCIPLINE)
        before = d.AsValueString() if d else u'—'
        if d and not d.IsReadOnly and d.AsInteger() != 1:
            d.Set(1)                                    # 1 — Архитектура
        names = []
        for n in (u'Подраздел', u'Sub-Discipline'):
            p = v.LookupParameter(n)
            if p is not None and not p.IsReadOnly and p.StorageType == StorageType.String:
                p.Set(SUB)
                names.append(n)
        log(u'   план «%s»: дисциплина %s -> %s; %s = «%s»' % (
            v.Name, before, d.AsValueString() if d else u'—', u', '.join(names) or u'ПОДРАЗДЕЛ НЕ ЗАПИСАН', SUB))


def grids():
    have = dict((g.Name, g) for g in FilteredElementCollector(doc).OfClass(Grid))
    for a, b in AXES.items():
        if a in have and b not in have:
            have[a].Name = b
            log(u'2. Ось «%s» -> «%s»' % (a, b))
        elif b in have and a not in have:
            log(u'2. Ось «%s» уже есть, «%s» нет — без изменений' % (b, a))
        else:
            log(u'2. ОСИ: «%s» %s, «%s» %s — проверить вручную' % (a, a in have, b, b in have))


def shapes():
    ds = dict((d.ApplicationDataId, d) for d in FilteredElementCollector(doc).OfClass(DirectShape).ToElements()
              if d.ApplicationId == u'agr17a')
    n = 0
    for guid, vol in sorted(ROOF_VOL.items()):
        if guid in STAIR['roof_delete'] or guid in [r['guid'] for r in STAIR['roof_clamp']]:
            continue
        d = ds.get(guid)
        p = d.LookupParameter(u'RUS_Volume') if d else None
        if p is None or p.IsReadOnly:
            log(u'   ОШИБКА: часть кровли %s — нет элемента или RUS_Volume' % guid)
            continue
        p.Set(float(vol))
        n += 1
    log(u'3. RUS_Volume частей кровли 427184: записано %d' % n)
    w = ds.get(DUP_WALL)
    if w is None:
        log(u'4. Стена 423961: уже удалена')
    else:
        doc.Delete(w.Id)
        log(u'4. Стена 423961 удалена (дубль внутри стены 410006)')


def ds_map():
    return dict((d.ApplicationDataId, d) for d in FilteredElementCollector(doc).OfClass(DirectShape).ToElements()
                if d.ApplicationId == u'agr17a')


def stair_shape(V, F):
    b = TessellatedShapeBuilder()
    b.OpenConnectedFaceSet(True)
    for f in F:
        b.AddFace(TessellatedFace(List[XYZ]([XYZ(V[i][0] * MM, V[i][1] * MM, V[i][2] * MM) for i in f]),
                                  ElementId.InvalidElementId))
    b.CloseConnectedFaceSet()
    b.Target = TessellatedShapeBuilderTarget.AnyGeometry
    b.Fallback = TessellatedShapeBuilderFallback.Mesh
    b.Build()
    return b.GetBuildResult().GetGeometricalObjects()


def move_one(d, what, x0, y0, dx, dy, dz=0.0):
    bb = d.get_BoundingBox(None)
    x, y = bb.Min.X / MM, bb.Min.Y / MM
    if abs(x - (x0 + dx)) < 3.0 and abs(y - (y0 + dy)) < 3.0:
        log(u'5. %s: уже на месте' % what)
    elif abs(x - x0) < 3.0 and abs(y - y0) < 3.0:
        ElementTransformUtils.MoveElement(doc, d.Id, XYZ(dx * MM, dy * MM, dz * MM))
        log(u'5. %s: сдвиг x %+.1f, y %+.1f, z %+.1f мм' % (what, dx, dy, dz))
    else:
        log(u'   ОШИБКА: %s стоит не там, где ожидалось (низ x %.1f, y %.1f мм) — не сдвигаю' % (what, x, y))


def stair():
    ds = ds_map()
    s = STAIR['stair']
    d = ds.get(s['guid'])
    if d is None:
        log(u'   ОШИБКА: нет лестницы 474062')
    else:
        bb = d.get_BoundingBox(None)
        if abs(bb.Min.Y / MM - (-380.0)) < 3.0 and abs(bb.Min.X / MM - 400.0) < 3.0:
            log(u'5. лестница 474062: уже утоплена в крыльцо')
        else:
            d.SetShape(stair_shape(s['verts'], s['faces']))
            setp(d, u'RUS_Volume', s['volume'])
            doc.Regenerate()
            bb = d.get_BoundingBox(None)
            log(u'5. лестница 474062: утоплена в крыльцо, x %.0f…%.0f, y %.0f…%.0f мм, объём %.3f м³'
                % (bb.Min.X / MM, bb.Max.X / MM, bb.Min.Y / MM, bb.Max.Y / MM, s['volume']))
    names = {u'27ZE0Oj5179gAyK$3FrIPh': u'ограждение ступеней 429161', u'27ZE0Oj5179gAyK$3FrIPd': u'ограждение ступеней 429157'}
    for r in STAIR['rails']:
        d = ds.get(r['guid'])
        if d is None:
            log(u'   ОШИБКА: нет элемента', names.get(r['guid'], r['guid']))
            continue
        move_one(d, names.get(r['guid'], r['guid']), r['x0'], -980.0, r['dx'], r['dy'])
    r = STAIR['ramp_rail']
    d = ds.get(r['guid'])
    if d is None:
        log(u'   ОШИБКА: нет ограждения пандуса 431030')
    else:
        move_one(d, u'ограждение пандуса 431030', d.get_BoundingBox(None).Min.X / MM, r['y0'], 0.0, r['dy'], r['dz'])


def solids_volume(d):
    o = Options()
    vol, mesh = 0.0, 0
    for g in d.get_Geometry(o):
        if isinstance(g, Solid):
            vol += g.Volume
        elif isinstance(g, Mesh):
            mesh += 1
    return vol / (MM ** 3) / 1e9, mesh


def setp(el, name, v):
    p = el.LookupParameter(name)
    if p is not None and not p.IsReadOnly:
        p.Set(float(v))
        return True
    return False


def cut_slabs():
    ds = ds_map()
    for s in STAIR['slabs']:
        d = ds.get(s['guid'])
        what = u'слой крыльца %s' % s['name']
        if d is None:
            log(u'   ОШИБКА: нет элемента', what)
            continue
        z0, z1 = s['z0'], s['z1']
        want = s['volume'] if s['volume'] is not None else None
        v_now, mesh = solids_volume(d)
        if not mesh and want is not None and abs(v_now - want) < 0.01:
            log(u'5. %s: вырез уже есть' % what)
            continue
        pts = [XYZ(x * MM, y * MM, z0 * MM) for x, y in s['loop']]
        cl = CurveLoop()
        for i in range(len(pts)):
            cl.Append(Line.CreateBound(pts[i], pts[(i + 1) % len(pts)]))
        loops = List[CurveLoop]()
        loops.Add(cl)
        geo = List[GeometryObject]()
        geo.Add(GeometryCreationUtilities.CreateExtrusionGeometry(loops, XYZ.BasisZ, (z1 - z0) * MM))
        d.SetShape(geo)
        if s['area'] is not None:
            setp(d, u'RUS_Area', s['area'])
        if s['volume'] is not None:
            setp(d, u'RUS_Volume', s['volume'])
        doc.Regenerate()
        log(u'5. %s: вырез под ступени, объём %.3f м³ (было %.3f)' % (what, solids_volume(d)[0], v_now))


def near(p, q, tol=3.0):
    return abs(p[0] - q[0]) < tol and abs(p[1] - q[1]) < tol


def zone_lines():
    for v in FilteredElementCollector(doc).OfClass(ViewPlan):
        if v.IsTemplate or v.ViewType != ViewType.AreaPlan:
            continue
        lines = list(FilteredElementCollector(doc, v.Id).OfCategory(BuiltInCategory.OST_AreaSchemeLines)
                     .WhereElementIsNotElementType())
        ends = []
        for ln in lines:
            c = ln.GeometryCurve
            a, b = c.GetEndPoint(0), c.GetEndPoint(1)
            ends.append((ln, (a.X / MM, a.Y / MM), (b.X / MM, b.Y / MM)))

        def find(seg):
            for ln, a, b in ends:
                if (near(a, seg[0]) and near(b, seg[1])) or (near(a, seg[1]) and near(b, seg[0])):
                    return ln
            return None
        old = [find(s) for s in ZONE_OLD]
        new = [find(s) for s in ZONE_NEW]
        if all(new):
            log(u'6. «%s»: контур у входа уже по границе участка' % v.Name)
            continue
        if not any(old):
            continue
        if not all(old):
            log(u'   ОШИБКА: «%s» — найдены не все линии контура у лестницы (%d из 3), не меняю'
                % (v.Name, len([o for o in old if o])))
            continue
        z = v.GenLevel.Elevation
        # точные концы — по самим линиям: верхний конец левой стороны выступа (y = −379) и пересечение правой
        # наклонной стороны с этой линией
        c0, c2 = old[0].GeometryCurve, old[2].GeometryCurve
        pa = max([c0.GetEndPoint(0), c0.GetEndPoint(1)], key=lambda q: q.Y)
        q0, q1 = sorted([c2.GetEndPoint(0), c2.GetEndPoint(1)], key=lambda q: q.Y)
        k = (pa.Y - q0.Y) / (q1.Y - q0.Y)
        px = XYZ(q0.X + (q1.X - q0.X) * k, pa.Y, z)
        pa = XYZ(pa.X, pa.Y, z)
        q1 = XYZ(q1.X, q1.Y, z)
        sk = SketchPlane.Create(doc, Plane.CreateByNormalAndOrigin(XYZ.BasisZ, XYZ(0, 0, z)))
        for o in old:
            doc.Delete(o.Id)
        doc.Create.NewAreaBoundaryLine(sk, Line.CreateBound(pa, px), v)
        doc.Create.NewAreaBoundaryLine(sk, Line.CreateBound(px, q1), v)
        log(u'6. «%s»: проекция лестницы за границей участка убрана из контура' % v.Name)
    doc.Regenerate()
    levels = sorted([lv.Elevation for lv in FilteredElementCollector(doc).OfClass(Level).ToElements()])
    tot = {}
    for a in FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Areas).WhereElementIsNotElementType():
        if a.Area <= 0:
            continue
        z0 = doc.GetElement(a.LevelId).Elevation
        up = [x for x in levels if x > z0 + 1e-6]
        am2 = a.Area * 0.09290304
        setp(a, u'RUS_Area', am2)
        if up:
            h = (up[0] - z0) / MM
            setp(a, u'RUS_Height', h)
            setp(a, u'RUS_Volume', am2 * h / 1000.0)
        sch = a.AreaScheme.Name if a.AreaScheme else u'?'
        tot[sch] = tot.get(sch, 0.0) + am2
    for k in sorted(tot):
        log(u'6. схема площадей «%s»: %.2f м²' % (k, tot[k]))


def roof():
    ds = ds_map()
    n_del = 0
    for guid in STAIR['roof_delete']:
        d = ds.get(guid)
        if d is not None:
            doc.Delete(d.Id)
            n_del += 1
    log(u'7. полосы свеса кровли за границей участка: удалено %d (из %d)' % (n_del, len(STAIR['roof_delete'])))
    for r in STAIR['roof_clamp']:
        d = ds.get(r['guid'])
        if d is None:
            log(u'   ОШИБКА: нет части кровли', r['guid'])
            continue
        if d.get_BoundingBox(None).Min.Y / MM > -381.0:
            setp(d, u'RUS_Volume', r['volume'])
            log(u'7. часть кровли %s: уже в границах участка, объём %.3f м³' % (r['guid'][-4:], r['volume']))
            continue
        b = TessellatedShapeBuilder()
        b.OpenConnectedFaceSet(False)
        V = r['verts']
        for f in r['faces']:
            b.AddFace(TessellatedFace(List[XYZ]([XYZ(V[i][0] * MM, V[i][1] * MM, V[i][2] * MM) for i in f]),
                                      ElementId.InvalidElementId))
        b.CloseConnectedFaceSet()
        b.Target = TessellatedShapeBuilderTarget.AnyGeometry
        b.Fallback = TessellatedShapeBuilderFallback.Mesh
        b.Build()
        d.SetShape(b.GetBuildResult().GetGeometricalObjects())
        setp(d, u'RUS_Volume', r['volume'])
        log(u'7. часть кровли %s: свес срезан по границе, объём %.3f м³' % (r['guid'][-4:], r['volume']))


def main():
    tr = Transaction(doc, u'Правки 30.11')
    o = tr.GetFailureHandlingOptions()
    o.SetFailuresPreprocessor(QuietWarnings())
    tr.SetFailureHandlingOptions(o)
    tr.Start()
    try:
        views()
        grids()
        shapes()
        roof()
        stair()
        cut_slabs()
        zone_lines()
        tr.Commit()
        log(u'ГОТОВО. Сохранить (Ctrl+S) и выгрузить IFC + TRM плагином «Строим просто»')
    except Exception as ex:
        if tr.HasStarted() and not tr.HasEnded():
            tr.RollBack()
        log(u'ОСТАНОВЛЕНО, изменения отменены:', ex)
    with io.open(os.path.join(HERE, 'fixes301_report.txt'), 'w', encoding='utf-8') as f:
        f.write(u'\n'.join(LOG))


main()
