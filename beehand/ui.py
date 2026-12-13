"""Interface: style panel (7/10 x 2/10 of the map), note window, tables dock."""
import csv
import os
from qgis.PyQt.QtCore import Qt, QEvent
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QToolButton, QCheckBox,
    QSlider, QDoubleSpinBox, QSpinBox, QSizePolicy, QDialog, QPlainTextEdit,
    QDialogButtonBox, QDockWidget, QTabWidget, QTableWidget, QTableWidgetItem,
    QPushButton, QWidget, QAbstractItemView)
from .manager import KINDS, clean

PALETTE = [
    "#000000", "#595959", "#8c8c8c", "#ffffff", "#e6194b", "#f58231",
    "#ffe119", "#bfef45", "#3cb44b", "#42d4f4", "#4363d8", "#911eb4",
    "#f032e6", "#fabed4", "#9a6324", "#800000", "#808000", "#469990",
    "#000075", "#ffd8b1", "#dcbeff", "#aaffc3", "#ff0000", "#00ffff",
]
TITLES = {"point": "Point", "line": "Line", "area": "Area", "brush": "Brush"}


class StylePanel(QFrame):
    """Overlay on the map: 70% wide, 20% high."""

    def __init__(self, plugin, canvas):
        super().__init__(canvas)
        self.plugin, self.cv = plugin, canvas
        self.kind, self.target, self._lock = "line", None, False
        self.setObjectName("beeHandStylePanel")
        self.setStyleSheet("#beeHandStylePanel{background-color:rgb(248,248,248);"
                           "border:1px solid #777;border-radius:6px;}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 4, 8, 6)
        outer.setSpacing(3)

        head = QHBoxLayout()
        self.title = QLabel()
        self.title.setStyleSheet("font-weight:bold;")
        self.chk_note = QCheckBox("Add a note (label)")
        self.chk_note.clicked.connect(self._note_toggled)
        close = QToolButton()
        close.setText("✕")
        close.setAutoRaise(True)
        close.clicked.connect(self.hide)
        head.addWidget(self.title)
        head.addStretch(1)
        head.addWidget(self.chk_note)
        head.addWidget(close)
        outer.addLayout(head)

        body = QHBoxLayout()
        grid = QGridLayout()
        grid.setSpacing(3)
        self.swatches = {}
        for i, col in enumerate(PALETTE):
            b = QToolButton()
            b.setCheckable(True)
            b.setMinimumSize(14, 14)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            b.setToolTip(col)
            b.setStyleSheet(f"QToolButton{{background:{col};border:1px solid #666;border-radius:3px;}}"
                            "QToolButton:checked{border:3px solid #111;}")
            b.clicked.connect(lambda _c, c=col: self.pick_color(c))
            grid.addWidget(b, i // 12, i % 12)
            self.swatches[col] = b
        body.addLayout(grid, 5)

        form = QGridLayout()
        form.setHorizontalSpacing(6)
        self.sl_w = QSlider(Qt.Horizontal)
        self.sl_w.setRange(1, 400)
        self.sp_w = QDoubleSpinBox()
        self.sp_w.setRange(0.1, 40.0)
        self.sp_w.setDecimals(1)
        self.sp_w.setSingleStep(0.1)
        self.sp_w.setSuffix(" mm")
        self.sl_t = QSlider(Qt.Horizontal)
        self.sl_t.setRange(0, 100)
        self.sp_t = QSpinBox()
        self.sp_t.setRange(0, 100)
        self.sp_t.setSuffix(" %")
        form.addWidget(QLabel("Width"), 0, 0)
        form.addWidget(self.sl_w, 0, 1)
        form.addWidget(self.sp_w, 0, 2)
        form.addWidget(QLabel("Transparency"), 1, 0)
        form.addWidget(self.sl_t, 1, 1)
        form.addWidget(self.sp_t, 1, 2)
        body.addLayout(form, 4)
        outer.addLayout(body, 1)

        self.sl_w.valueChanged.connect(lambda v: self._width(v / 10.0))
        self.sp_w.valueChanged.connect(self._width)
        self.sl_t.valueChanged.connect(self._trasp)
        self.sp_t.valueChanged.connect(self._trasp)
        canvas.installEventFilter(self)
        self.hide()

    # --- position
    def eventFilter(self, obj, ev):
        if obj is self.cv and ev.type() == QEvent.Resize and self.isVisible():
            self.reposition()
        return False

    def reposition(self):
        w, h = int(self.cv.width() * 0.7), int(self.cv.height() * 0.2)
        self.setGeometry((self.cv.width() - w) // 2, self.cv.height() - h - 8, w, h)

    # --- opening
    def open_for(self, kind, target):
        self.kind, self.target = kind, target
        st = self.plugin.defaults[kind]
        self._lock = True
        self.sp_w.setValue(st["width"])
        self.sl_w.setValue(int(round(st["width"] * 10)))
        self.sp_t.setValue(st["transp"])
        self.sl_t.setValue(st["transp"])
        for c, b in self.swatches.items():
            b.setChecked(c.lower() == st["color"].lower())
        self.chk_note.setVisible(kind != "brush")
        self.chk_note.setChecked(self.plugin.notes_enabled)
        self._lock = False
        self.title.setText(f"{TITLES[kind]} no. {target[1]} – style" if target
                           else f"{TITLES[kind]} – style for the next drawings")
        self.reposition()
        self.show()
        self.raise_()

    # --- changes
    def _push(self, **vals):
        self.plugin.defaults[self.kind].update(vals)
        self.plugin.save_defaults(self.kind)
        if self.target:
            self.plugin.manager.update(self.target[0], self.target[1], vals)

    def pick_color(self, col):
        if self._lock:
            return
        for c, b in self.swatches.items():
            b.setChecked(c == col)
        self._push(color=col)

    def _width(self, v):
        if self._lock:
            return
        self._lock = True
        self.sp_w.setValue(v)
        self.sl_w.setValue(int(round(v * 10)))
        self._lock = False
        self._push(width=float(v))

    def _trasp(self, v):
        if self._lock:
            return
        self._lock = True
        self.sp_t.setValue(v)
        self.sl_t.setValue(v)
        self._lock = False
        self._push(transp=int(v))

    def _note_toggled(self, on):
        self.plugin.set_notes(on)
        if on and self.target:
            self.plugin.open_note(*self.target)


class NoteDialog(QDialog):
    """Small, resizable window for the label text."""

    def __init__(self, parent, title, text, on_save):
        super().__init__(parent, Qt.Tool)
        self.setWindowTitle(title)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(300, 130)
        self.on_save = on_save
        lay = QVBoxLayout(self)
        self.edit = QPlainTextEdit(text)
        lay.addWidget(self.edit)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def accept(self):
        self.on_save(self.edit.toPlainText().strip())
        super().accept()


class TablesDock(QDockWidget):
    COLS = ["id", "type", "color", "transp. %", "width (mm)", "note"]
    LABELS = {"point": "Points", "line": "Lines", "area": "Areas"}

    def __init__(self, plugin, parent):
        super().__init__("beeHand – Tables", parent)
        self.setObjectName("beeHandTables")
        self.plugin = plugin
        root = QWidget()
        lay = QVBoxLayout(root)
        self.tabs = QTabWidget()
        self.tables = {}
        for kind in KINDS:
            t = QTableWidget(0, len(self.COLS))
            t.setHorizontalHeaderLabels(self.COLS)
            t.setSelectionBehavior(QAbstractItemView.SelectRows)
            t.setEditTriggers(QAbstractItemView.NoEditTriggers)
            t.horizontalHeader().setStretchLastSection(True)
            t.itemSelectionChanged.connect(lambda k=kind: self._on_selection(k))
            t.cellDoubleClicked.connect(lambda r, c, k=kind: self._on_double(k, r))
            self.tables[kind] = t
            self.tabs.addTab(t, self.LABELS[kind])
        lay.addWidget(self.tabs)
        row = QHBoxLayout()
        b1 = QPushButton("Refresh")
        b1.clicked.connect(self.refresh)
        b2 = QPushButton("Export CSV to the beeHand folder")
        b2.clicked.connect(self.export_csv)
        row.addWidget(b1)
        row.addWidget(b2)
        lay.addLayout(row)
        lay.addWidget(QLabel("Select a row to select the geometry; double-click to edit the note."))
        self.setWidget(root)
        plugin.manager.changed.connect(self._maybe_refresh)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.refresh()

    def _maybe_refresh(self):
        if self.isVisible():
            self.refresh()

    def refresh(self):
        for kind, t in self.tables.items():
            lyr = self.plugin.manager.layer(kind)
            t.blockSignals(True)
            t.setRowCount(0)
            if lyr:
                feats = sorted(lyr.getFeatures(), key=lambda f: clean(f["id"], 0))
                t.setRowCount(len(feats))
                for r, f in enumerate(feats):
                    vals = [f["id"], f["type"], f["color"], f["transp"], f["width"], f["note"]]
                    for c, v in enumerate(vals):
                        it = QTableWidgetItem()
                        v = clean(v)
                        it.setData(Qt.DisplayRole, v if isinstance(v, (int, float)) else (v or ""))
                        if c == 0:
                            it.setData(Qt.UserRole, f.id())
                        if c == 2 and v and QColor(v).isValid():
                            it.setBackground(QColor(v))
                            it.setForeground(QColor("#000000" if QColor(v).lightness() > 128 else "#ffffff"))
                        t.setItem(r, c, it)
            t.blockSignals(False)

    def _on_selection(self, kind):
        t, m = self.tables[kind], self.plugin.manager
        fids = [t.item(i.row(), 0).data(Qt.UserRole) for i in t.selectionModel().selectedRows()]
        for k, lyr in m.layers().items():
            lyr.removeSelection()
        lyr = m.layer(kind)
        if lyr and fids:
            lyr.selectByIds(fids)
            cv = self.plugin.canvas
            if len(fids) == 1:
                cv.panToSelected(lyr)
            cv.flashFeatureIds(lyr, fids)

    def _on_double(self, kind, row):
        nid = self.tables[kind].item(row, 0).data(Qt.DisplayRole)
        self.plugin.open_note(kind, nid)

    def export_csv(self):
        m = self.plugin.manager
        if not m.layers():
            self.plugin.iface.messageBar().pushWarning("beeHand", "No beeHand layers to export.")
            return
        m.ensure_storage()
        out = os.path.join(m.folder(), "tables")
        os.makedirs(out, exist_ok=True)
        for kind, lyr in m.layers().items():
            with open(os.path.join(out, f"{self.LABELS[kind].lower()}.csv"), "w",
                      newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh, delimiter=";")
                w.writerow(["id", "type", "color", "transp", "width", "note"])
                for f in sorted(lyr.getFeatures(), key=lambda f: clean(f["id"], 0)):
                    w.writerow([clean(f[n], "") for n in ("id", "type", "color", "transp", "width", "note")])
        self.plugin.iface.messageBar().pushSuccess("beeHand", f"Tables exported to {out}")
