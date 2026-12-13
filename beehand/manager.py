"""beeHand layer management: creation, styling, labels, storage and CRUD."""
import os
from qgis.PyQt.QtCore import QObject, pyqtSignal, QSizeF
from qgis.PyQt.QtGui import QColor
from qgis.core import (
    Qgis, QgsProject, QgsVectorLayer, QgsFeature, QgsFeatureRequest,
    QgsCoordinateTransform, QgsVectorFileWriter, QgsMarkerSymbol, QgsLineSymbol,
    QgsFillSymbol, QgsProperty, QgsSingleSymbolRenderer, QgsPalLayerSettings,
    QgsTextFormat, QgsTextBackgroundSettings, QgsVectorLayerSimpleLabeling,
    QgsWkbTypes, NULL)
from .compat import pick, sl_prop

KINDS = ("point", "line", "area")
NAMES = {"point": "beeHand points", "line": "beeHand lines", "area": "beeHand areas"}
TABLES = {"point": "beehand_points", "line": "beehand_lines", "area": "beehand_areas"}
GEOM = {"point": "Point", "line": "MultiLineString", "area": "MultiPolygon"}
FIELDS = ("field=id:integer&field=type:string(20)&field=color:string(9)"
          "&field=transp:integer&field=width:double&field=note:string(2000)")
ALPHA_EXPR = 'set_color_part("color", \'alpha\', (100 - "transp") * 2.55)'


def clean(v, default=None):
    return default if v is None or v == NULL else v


# ---------------------------------------------------------------- style
def style_layer(layer, kind):
    if kind == "point":
        sym = QgsMarkerSymbol.createSimple(
            {"name": "circle", "color": "#e6194b", "outline_style": "no", "size": "4"})
        sl = sym.symbolLayer(0)
        sl.setDataDefinedProperty(sl_prop("FillColor"), QgsProperty.fromExpression(ALPHA_EXPR))
        sl.setDataDefinedProperty(sl_prop("Size"), QgsProperty.fromField("width"))
    elif kind == "line":
        sym = QgsLineSymbol.createSimple(
            {"line_color": "#4363d8", "line_width": "1", "capstyle": "round", "joinstyle": "round"})
        sl = sym.symbolLayer(0)
        sl.setDataDefinedProperty(sl_prop("StrokeColor"), QgsProperty.fromExpression(ALPHA_EXPR))
        sl.setDataDefinedProperty(sl_prop("StrokeWidth"), QgsProperty.fromField("width"))
    else:
        sym = QgsFillSymbol.createSimple(
            {"color": "#3cb44b", "outline_color": "#3cb44b", "outline_width": "0.6"})
        sl = sym.symbolLayer(0)
        sl.setDataDefinedProperty(sl_prop("FillColor"), QgsProperty.fromExpression(ALPHA_EXPR))
        sl.setDataDefinedProperty(sl_prop("StrokeColor"), QgsProperty.fromField("color"))
        sl.setDataDefinedProperty(sl_prop("StrokeWidth"), QgsProperty.fromField("width"))
        sl.setDataDefinedProperty(
            sl_prop("StrokeStyle"),
            QgsProperty.fromExpression("CASE WHEN \"type\"='brush' THEN 'no' ELSE 'solid' END"))
    layer.setRenderer(QgsSingleSymbolRenderer(sym))


def label_layer(layer, kind):
    s = QgsPalLayerSettings()
    s.fieldName = "note"
    s.isExpression = False
    s.displayAll = True
    fmt = QgsTextFormat()
    fmt.setSize(10)
    fmt.setColor(QColor(20, 20, 20))
    bg = QgsTextBackgroundSettings()
    bg.setEnabled(True)
    bg.setType(pick(lambda: QgsTextBackgroundSettings.ShapeType.ShapeRectangle,
                    lambda: QgsTextBackgroundSettings.ShapeRectangle))
    bg.setSizeType(pick(lambda: QgsTextBackgroundSettings.SizeType.SizeBuffer,
                        lambda: QgsTextBackgroundSettings.SizeBuffer))
    bg.setSize(QSizeF(1.2, 0.8))
    bg.setSizeUnit(pick(lambda: Qgis.RenderUnit.Millimeters,
                        lambda: Qgis.RenderUnit.RenderMillimeters))
    bg.setFillColor(QColor(255, 255, 255, 128))      # white at 50% transparency
    bg.setStrokeColor(QColor(255, 255, 255, 0))
    bg.setStrokeWidth(0)
    fmt.setBackground(bg)
    s.setFormat(fmt)
    over = pick(lambda: Qgis.LabelPlacement.OverPoint, lambda: QgsPalLayerSettings.OverPoint)
    if kind == "point":                              # top right
        s.placement = over
        s.quadOffset = pick(lambda: Qgis.LabelQuadrantPosition.AboveRight,
                            lambda: QgsPalLayerSettings.QuadrantAboveRight)
        s.xOffset = 2.0
        s.yOffset = 2.0
    elif kind == "line":                             # follows the line
        s.placement = pick(lambda: Qgis.LabelPlacement.Curved, lambda: QgsPalLayerSettings.Curved)
        try:
            ls = s.lineSettings()
            flag = Qgis.LabelLinePlacementFlag
            ls.setPlacementFlags(flag.OnLine | flag.MapOrientation)
            s.setLineSettings(ls)
        except Exception:
            pass
    else:                                            # centered in the area
        s.placement = over
        s.quadOffset = pick(lambda: Qgis.LabelQuadrantPosition.Over,
                            lambda: QgsPalLayerSettings.QuadrantOver)
        s.centroidInside = True
    layer.setLabeling(QgsVectorLayerSimpleLabeling(s))
    layer.setLabelsEnabled(True)


def decorate(layer, kind):
    layer.setCustomProperty("beehand", kind)
    style_layer(layer, kind)
    label_layer(layer, kind)
    layer.triggerRepaint()


# ---------------------------------------------------------------- manager
class LayerManager(QObject):
    changed = pyqtSignal()

    def __init__(self, iface):
        super().__init__()
        self.iface = iface
        self.canvas = iface.mapCanvas()

    # --- paths
    def folder(self):
        base = QgsProject.instance().absolutePath() or os.path.expanduser("~")
        return os.path.join(base, "beeHand")

    def gpkg_path(self):
        return os.path.join(self.folder(), "beehand.gpkg")

    # --- layers
    def layer(self, kind):
        for lyr in QgsProject.instance().mapLayers().values():
            if isinstance(lyr, QgsVectorLayer) and lyr.customProperty("beehand") == kind:
                return lyr
        return None

    def layers(self):
        return {k: self.layer(k) for k in KINDS if self.layer(k)}

    def create_layers(self):
        proj = QgsProject.instance()
        crs = self.canvas.mapSettings().destinationCrs()
        root = proj.layerTreeRoot()
        group = root.findGroup("beeHand") or root.insertGroup(0, "beeHand")
        for kind in ("area", "line", "point"):          # points stay on top
            if self.layer(kind):
                continue
            lyr = None
            if os.path.exists(self.gpkg_path()):
                cand = QgsVectorLayer(f"{self.gpkg_path()}|layername={TABLES[kind]}", NAMES[kind], "ogr")
                if cand.isValid():
                    lyr = cand
            if lyr is None:
                uri = f"{GEOM[kind]}?crs={crs.authid() or 'EPSG:4326'}&{FIELDS}"
                lyr = QgsVectorLayer(uri, NAMES[kind], "memory")
            decorate(lyr, kind)
            proj.addMapLayer(lyr, False)
            group.insertLayer(0, lyr)

    def ensure_storage(self):
        """On the first geometry, creates the 'beeHand' folder and moves the temporary layers into a GeoPackage."""
        mem = [k for k in KINDS if self.layer(k) and self.layer(k).providerType() == "memory"]
        if not mem:
            return True
        os.makedirs(self.folder(), exist_ok=True)
        path = self.gpkg_path()
        ctx = QgsProject.instance().transformContext()
        for kind in mem:
            lyr = self.layer(kind)
            opts = QgsVectorFileWriter.SaveVectorOptions()
            opts.driverName = "GPKG"
            opts.layerName = TABLES[kind]
            opts.fileEncoding = "UTF-8"
            opts.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteLayer
                                         if os.path.exists(path)
                                         else QgsVectorFileWriter.CreateOrOverwriteFile)
            res = QgsVectorFileWriter.writeAsVectorFormatV3(lyr, path, ctx, opts)
            if res[0] != QgsVectorFileWriter.NoError:
                self.iface.messageBar().pushWarning("beeHand", f"Cannot create {path}: {res[1]}")
                return False
            lyr.setDataSource(f"{path}|layername={TABLES[kind]}", NAMES[kind], "ogr")
            decorate(lyr, kind)
        self.iface.messageBar().pushInfo("beeHand", f"Folder created: {self.folder()}")
        return True

    # --- CRUD
    def next_id(self, lyr):
        v = lyr.maximumValue(lyr.fields().indexOf("id"))
        try:
            return int(v) + 1
        except (TypeError, ValueError):
            return 1

    @staticmethod
    def _normalize(kind, g):
        wkb = {"point": pick(lambda: Qgis.WkbType.Point, lambda: QgsWkbTypes.Point),
               "line": pick(lambda: Qgis.WkbType.MultiLineString, lambda: QgsWkbTypes.MultiLineString),
               "area": pick(lambda: Qgis.WkbType.MultiPolygon, lambda: QgsWkbTypes.MultiPolygon)}[kind]
        if g.wkbType() == wkb:
            return g
        res = g.coerceToType(wkb)
        return res[0] if res else None

    def add_feature(self, kind, geom_canvas, attrs):
        if not self.layer(kind):
            self.create_layers()
        self.ensure_storage()
        lyr = self.layer(kind)
        g = type(geom_canvas)(geom_canvas)
        canvas_crs = self.canvas.mapSettings().destinationCrs()
        if lyr.crs() != canvas_crs:
            g.transform(QgsCoordinateTransform(canvas_crs, lyr.crs(), QgsProject.instance()))
        g = self._normalize(kind, g)
        if g is None or g.isEmpty():
            return None
        f = QgsFeature(lyr.fields())
        f.setGeometry(g)
        nid = self.next_id(lyr)
        f.setAttribute("id", nid)
        for k, v in attrs.items():
            f.setAttribute(k, v)
        ok = lyr.addFeature(f) if lyr.isEditable() else lyr.dataProvider().addFeatures([f])[0]
        if not ok:
            return None
        lyr.updateExtents()
        lyr.triggerRepaint()
        self.changed.emit()
        return nid

    def find_feature(self, kind, nid):
        lyr = self.layer(kind)
        if not lyr:
            return None
        req = QgsFeatureRequest()
        req.setFilterExpression(f'"id" = {int(nid)}')
        req.setLimit(1)
        for f in lyr.getFeatures(req):
            return f
        return None

    def update(self, kind, nid, values):
        lyr = self.layer(kind)
        f = self.find_feature(kind, nid)
        if not lyr or not f:
            return False
        idx = {lyr.fields().indexOf(k): v for k, v in values.items()}
        if lyr.isEditable():
            for i, v in idx.items():
                lyr.changeAttributeValue(f.id(), i, v)
        else:
            lyr.dataProvider().changeAttributeValues({f.id(): idx})
        lyr.triggerRepaint()
        self.changed.emit()
        return True

    def delete(self, kind, fids):
        lyr = self.layer(kind)
        if not lyr or not fids:
            return
        if lyr.isEditable():
            lyr.deleteFeatures(list(fids))
        else:
            lyr.dataProvider().deleteFeatures(list(fids))
        lyr.triggerRepaint()
        self.changed.emit()
