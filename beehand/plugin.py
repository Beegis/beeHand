"""Main class of the beeHand plugin."""
import os
from datetime import datetime
from qgis.PyQt.QtCore import Qt, QPoint, QSize, QRect
from qgis.PyQt.QtGui import QPainter, QColor, QPainterPath, QPolygonF
from qgis.PyQt.QtCore import QPointF
from qgis.core import QgsGeometry
from qgis.PyQt.QtSvg import QSvgGenerator
from qgis.PyQt.QtWidgets import QAction
from qgis.core import (QgsProject, QgsSettings, QgsMapSettings,
                       QgsMapRendererCustomPainterJob)
from .graphics import icon
from .manager import LayerManager, KINDS, clean
from .tools import DrawTool, EraserTool, LassoTool
from .ui import StylePanel, NoteDialog, TablesDock

DEFAULTS = {
    "point": {"color": "#e6194b", "width": 4.0, "transp": 0},
    "line": {"color": "#4363d8", "width": 1.0, "transp": 0},
    "area": {"color": "#3cb44b", "width": 0.6, "transp": 50},
    "brush": {"color": "#ffe119", "width": 8.0, "transp": 50},
}
TYPE_NAMES = {"point": "point", "line": "line", "area": "area", "brush": "brush"}


class BeeHandPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.canvas = iface.mapCanvas()
        self.manager = LayerManager(iface)
        self.defaults = self._load_defaults()
        self.notes_enabled = QgsSettings().value("beeHand/notes", False, type=bool)
        self.note_dialog = None
        self.actions, self.tools = [], {}
        self.toolbar = self.style_panel = self.tables = None

    # --- settings
    def _load_defaults(self):
        s, out = QgsSettings(), {}
        for k, d in DEFAULTS.items():
            out[k] = {
                "color": str(s.value(f"beeHand/{k}/color", d["color"])),
                "width": float(s.value(f"beeHand/{k}/width", d["width"])),
                "transp": int(float(s.value(f"beeHand/{k}/transp", d["transp"]))),
            }
        return out

    def save_defaults(self, kind):
        s = QgsSettings()
        for f, v in self.defaults[kind].items():
            s.setValue(f"beeHand/{kind}/{f}", v)

    def set_notes(self, on):
        self.notes_enabled = bool(on)
        QgsSettings().setValue("beeHand/notes", self.notes_enabled)

    # --- GUI
    def _action(self, name, text, slot, checkable=False):
        a = QAction(icon(name), text, self.iface.mainWindow())
        a.setCheckable(checkable)
        a.triggered.connect(slot)
        self.toolbar.addAction(a)
        self.iface.addPluginToMenu("&beeHand", a)
        self.actions.append(a)
        return a

    def _tool_action(self, name, text, tool):
        a = self._action(name, text, lambda _c=False, t=tool: self.canvas.setMapTool(t), True)
        tool.setAction(a)
        self.tools[name] = tool

    def initGui(self):
        self.toolbar = self.iface.addToolBar("beeHand")
        self.toolbar.setObjectName("beeHandToolbar")
        self.style_panel = StylePanel(self, self.canvas)
        self.tables = TablesDock(self, self.iface.mainWindow())
        self.iface.addDockWidget(Qt.RightDockWidgetArea, self.tables)
        self.tables.hide()

        self._action("new", "beeHand: create the layers (points, lines, areas)", self.create_layers)
        self._tool_action("point", "beeHand: red pencil – points", DrawTool(self, "point"))
        self._tool_action("line", "beeHand: blue pencil – lines", DrawTool(self, "line"))
        self._tool_action("area", "beeHand: green pencil – areas", DrawTool(self, "area"))
        self._tool_action("brush", "beeHand: brush – freehand coloring", DrawTool(self, "brush"))
        self._tool_action("eraser", "beeHand: eraser – delete", EraserTool(self))
        self._tool_action("svg", "beeHand: save as SVG the area selected with the lasso", LassoTool(self, self.export_svg))
        self._action("table", "beeHand: tables of points, lines, areas", self.toggle_tables)

    def unload(self):
        for t in self.tools.values():
            self.canvas.unsetMapTool(t)
        for a in self.actions:
            self.iface.removePluginMenu("&beeHand", a)
        if self.toolbar:
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar.deleteLater()
        if self.style_panel:
            self.style_panel.deleteLater()
        if self.tables:
            self.iface.removeDockWidget(self.tables)
            self.tables.deleteLater()

    # --- actions
    def create_layers(self, _c=False):
        self.manager.create_layers()
        self.iface.messageBar().pushInfo(
            "beeHand", "beeHand group ready (points, lines, areas). "
                       "The 'beeHand' folder will be created at the first drawing.")

    def toggle_tables(self, _c=False):
        self.tables.setVisible(not self.tables.isVisible())

    # --- insertion
    def insert(self, draw_kind, geom):
        layer_kind = "area" if draw_kind == "brush" else draw_kind
        st = self.defaults[draw_kind]
        nid = self.manager.add_feature(layer_kind, geom, {
            "type": TYPE_NAMES[draw_kind], "color": st["color"], "transp": st["transp"],
            "width": st["width"], "note": ""})
        if nid is None:
            return
        self.style_panel.open_for(draw_kind, (layer_kind, nid))
        if self.notes_enabled and draw_kind != "brush":
            self.open_note(layer_kind, nid)

    # --- notes
    def open_note(self, kind, nid):
        f = self.manager.find_feature(kind, nid)
        if not f:
            return
        if self.note_dialog:
            try:
                self.note_dialog.accept()
            except RuntimeError:
                pass
            self.note_dialog = None
        text = clean(f["note"], "")
        label = {"point": "point", "line": "line", "area": "area"}[kind]
        dlg = NoteDialog(self.iface.mainWindow(), f"Note – {label} no. {nid}", str(text),
                         lambda t, k=kind, i=nid: self.manager.update(k, i, {"note": t}))
        dlg.destroyed.connect(lambda *_: setattr(self, "note_dialog", None))
        dlg.move(self.canvas.mapToGlobal(QPoint(max(0, (self.canvas.width() - dlg.width()) // 2), 12)))
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        dlg.edit.setFocus()
        self.note_dialog = dlg

    def label_hit(self, event):
        """If the click falls on a beeHand label, returns (kind, id)."""
        try:
            res = self.canvas.labelingResults(False)
            if not res:
                return None
            for lp in res.labelsAtPosition(event.mapPoint()):
                lyr = QgsProject.instance().mapLayer(lp.layerID)
                kind = lyr.customProperty("beehand") if lyr else None
                if kind in KINDS:
                    return kind, int(lyr.getFeature(lp.featureId)["id"])
        except Exception:
            return None
        return None

    # --- SVG export
    def export_svg(self, pts):
        lasso = QgsGeometry.fromPolygonXY([pts + [pts[0]]]).makeValid()
        rect = lasso.boundingBox()
        if rect.width() <= 0 or rect.height() <= 0:
            return
        m = self.manager
        order = [m.layer(k) for k in ("point", "line", "area")]
        layers = [l for l in order if l]
        if not layers or sum(l.featureCount() for l in layers) == 0:
            self.iface.messageBar().pushWarning("beeHand", "There are no beeHand drawings to export.")
            return
        m.ensure_storage()
        out = os.path.join(m.folder(), "svg")
        os.makedirs(out, exist_ok=True)
        path = os.path.join(out, f"beeHand_{datetime.now():%Y%m%d_%H%M%S}.svg")
        w = 1200
        h = max(1, int(round(w * rect.height() / rect.width())))
        ms = QgsMapSettings()
        ms.setDestinationCrs(self.canvas.mapSettings().destinationCrs())
        ms.setTransformContext(QgsProject.instance().transformContext())
        ms.setLayers(layers)
        ms.setExtent(rect)
        ms.setOutputSize(QSize(w, h))
        ms.setOutputDpi(96)
        ms.setBackgroundColor(QColor(0, 0, 0, 0))
        gen = QSvgGenerator()
        gen.setFileName(path)
        gen.setSize(QSize(w, h))
        gen.setViewBox(QRect(0, 0, w, h))
        gen.setResolution(96)
        gen.setTitle("beeHand")
        p = QPainter()
        p.begin(gen)
        p.setRenderHint(QPainter.Antialiasing, True)
        m2p = ms.mapToPixel()
        poly = QPolygonF()
        for q in pts:
            pp = m2p.transform(q)
            poly.append(QPointF(pp.x(), pp.y()))
        clip = QPainterPath()
        clip.addPolygon(poly)
        clip.closeSubpath()
        p.setClipPath(clip)          # only the inside of the lasso is kept in the SVG
        job = QgsMapRendererCustomPainterJob(ms, p)
        job.start()
        job.waitForFinished()
        p.end()
        self.iface.messageBar().pushSuccess("beeHand", f"SVG saved: {path}")
