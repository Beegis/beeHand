"""Map tools: freehand drawing, brush, eraser, lasso selection for SVG export."""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.core import (Qgis, QgsGeometry, QgsPointXY, QgsRectangle, QgsFeatureRequest,
                       QgsCoordinateTransform, QgsProject, QgsWkbTypes)
from qgis.gui import QgsMapTool, QgsRubberBand
from .compat import pick
from .graphics import cursor
from .manager import KINDS


def _rb(cv, line):
    gt = (pick(lambda: Qgis.GeometryType.Line, lambda: QgsWkbTypes.LineGeometry) if line
          else pick(lambda: Qgis.GeometryType.Polygon, lambda: QgsWkbTypes.PolygonGeometry))
    return QgsRubberBand(cv, gt)


class DrawTool(QgsMapTool):
    """kind: point | line | area | brush"""

    def __init__(self, plugin, kind):
        super().__init__(plugin.canvas)
        self.plugin, self.kind, self.cv = plugin, kind, plugin.canvas
        self.rb, self.pts = None, []
        self.drawing = False
        self.label_target = None
        self.setCursor(cursor(kind))

    def activate(self):
        super().activate()
        self.plugin.style_panel.open_for(self.kind, None)

    def deactivate(self):
        self._clear()
        self.plugin.style_panel.hide()
        super().deactivate()

    # --- rubber band
    def _clear(self):
        if self.rb:
            self.rb.reset()
            self.cv.scene().removeItem(self.rb)
            self.rb = None
        self.pts, self.drawing = [], False

    def _make_rb(self):
        st = self.plugin.defaults[self.kind]
        col = QColor(st["color"])
        col.setAlpha(int(255 * (100 - st["transp"]) / 100))
        if self.kind == "point":
            return
        if self.kind == "area":
            self.rb = _rb(self.cv, False)
            fill = QColor(col)
            fill.setAlpha(int(col.alpha() * 0.5))
            self.rb.setFillColor(fill)
            self.rb.setStrokeColor(col)
            self.rb.setWidth(max(1, int(st["width"] / 25.4 * self.cv.mapSettings().outputDpi())))
        else:
            self.rb = _rb(self.cv, True)
            self.rb.setColor(col)
            w = st["width"] / 25.4 * self.cv.mapSettings().outputDpi()
            self.rb.setWidth(max(1, int(w)))

    # --- events
    def canvasPressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        hit = self.plugin.label_hit(e)
        if hit:
            self.label_target = hit
            return
        self.label_target = None
        self.drawing = True
        pt = QgsPointXY(e.mapPoint())
        self.pts = [pt]
        self._make_rb()
        if self.rb:
            self.rb.addPoint(pt)

    def canvasMoveEvent(self, e):
        if not self.drawing or self.kind == "point":
            return
        pt = QgsPointXY(e.mapPoint())
        if self.pts[-1].distance(pt) < 2 * self.cv.mapSettings().mapUnitsPerPixel():
            return
        self.pts.append(pt)
        self.rb.addPoint(pt)

    def canvasReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.label_target:
            kind, nid = self.label_target
            self.label_target = None
            self.plugin.open_note(kind, nid)
            return
        if not self.drawing:
            return
        pts = list(self.pts)
        self._clear()
        geom = self._build(pts)
        if geom is not None and not geom.isEmpty():
            self.plugin.insert(self.kind, geom)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._clear()

    # --- geometries
    def _build(self, pts):
        ms = self.cv.mapSettings()
        mupp = ms.mapUnitsPerPixel()
        if self.kind == "point":
            return QgsGeometry.fromPointXY(pts[0])
        if self.kind == "line":
            if len(pts) < 2:
                return None
            g = QgsGeometry.fromPolylineXY(pts).simplify(mupp)
            sm = g.smooth(1, 0.25)
            return sm if sm and not sm.isEmpty() else g
        if self.kind == "area":
            if len(pts) < 3:
                return None
            g = QgsGeometry.fromPolygonXY([pts + [pts[0]]])
            s = g.simplify(mupp)
            g = s if s and not s.isEmpty() else g
            return g.makeValid()
        # brush: buffered stroke -> filled polygon
        st = self.plugin.defaults["brush"]
        width_map = st["width"] / 25.4 * ms.outputDpi() * mupp
        base = (QgsGeometry.fromPointXY(pts[0]) if len(pts) == 1
                else QgsGeometry.fromPolylineXY(pts))
        return base.buffer(width_map / 2.0, 8)


class EraserTool(QgsMapTool):
    RADIUS_PX = 7

    def __init__(self, plugin):
        super().__init__(plugin.canvas)
        self.plugin, self.cv = plugin, plugin.canvas
        self.active = False
        self.setCursor(cursor("eraser"))

    def activate(self):
        super().activate()
        self.plugin.style_panel.hide()

    def canvasPressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.active = True
            self._erase(e.mapPoint())

    def canvasMoveEvent(self, e):
        if self.active:
            self._erase(e.mapPoint())

    def canvasReleaseEvent(self, e):
        self.active = False

    def _erase(self, pt):
        r = self.RADIUS_PX * self.cv.mapSettings().mapUnitsPerPixel()
        rect = QgsRectangle(pt.x() - r, pt.y() - r, pt.x() + r, pt.y() + r)
        ccrs = self.cv.mapSettings().destinationCrs()
        for kind in KINDS:
            lyr = self.plugin.manager.layer(kind)
            if not lyr:
                continue
            lr = rect
            if lyr.crs() != ccrs:
                lr = QgsCoordinateTransform(ccrs, lyr.crs(), QgsProject.instance()).transformBoundingBox(rect)
            probe = QgsGeometry.fromRect(lr)
            req = QgsFeatureRequest()
            req.setFilterRect(lr)
            ids = [f.id() for f in lyr.getFeatures(req) if f.geometry().intersects(probe)]
            if ids:
                self.plugin.manager.delete(kind, ids)


class LassoTool(QgsMapTool):
    """Freehand lasso: calls on_done(list of QgsPointXY) on release."""

    def __init__(self, plugin, on_done):
        super().__init__(plugin.canvas)
        self.plugin, self.cv, self.on_done = plugin, plugin.canvas, on_done
        self.pts, self.rb = [], None
        self.setCursor(Qt.CrossCursor)

    def activate(self):
        super().activate()
        self.plugin.style_panel.hide()

    def _reset(self):
        if self.rb:
            self.rb.reset()
            self.cv.scene().removeItem(self.rb)
            self.rb = None
        self.pts = []

    def deactivate(self):
        self._reset()
        super().deactivate()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._reset()

    def canvasPressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        self._reset()
        pt = QgsPointXY(e.mapPoint())
        self.pts = [pt]
        self.rb = _rb(self.cv, False)
        self.rb.setStrokeColor(QColor(255, 120, 0))
        self.rb.setFillColor(QColor(255, 120, 0, 40))
        self.rb.setWidth(2)
        self.rb.addPoint(pt)

    def canvasMoveEvent(self, e):
        if not self.pts:
            return
        pt = QgsPointXY(e.mapPoint())
        if self.pts[-1].distance(pt) < 2 * self.cv.mapSettings().mapUnitsPerPixel():
            return
        self.pts.append(pt)
        self.rb.addPoint(pt)

    def canvasReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or not self.pts:
            return
        pts = list(self.pts)
        self._reset()
        if len(pts) >= 3:
            self.on_done(pts)
