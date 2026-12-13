"""Toolbar icons and cursors, drawn in code (no external files)."""
from qgis.PyQt.QtCore import Qt, QPointF, QRectF
from qgis.PyQt.QtGui import (QPixmap, QPainter, QColor, QPen, QPolygonF, QIcon,
                             QCursor, QFont, QPainterPath)

SIZE = 32
PENCIL = {"point": QColor(220, 30, 30), "line": QColor(30, 80, 220), "area": QColor(30, 160, 60)}
DARK = QColor(40, 40, 40)


def _canvas(px=SIZE):
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.scale(px / float(SIZE), px / float(SIZE))   # logical coordinates are always 32x32
    return pm, p


def _poly(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _pencil(p, body):
    p.save()
    p.translate(3, 29)
    p.rotate(-45)
    p.setPen(QPen(DARK, 0.9))
    p.setBrush(QColor(240, 210, 160))
    p.drawPolygon(_poly((0, 0), (8, -2.8), (8, 2.8)))
    p.setBrush(DARK)
    p.drawPolygon(_poly((0, 0), (2.6, -0.95), (2.6, 0.95)))
    p.setBrush(body)
    p.drawRect(QRectF(8, -2.8, 16, 5.6))
    p.setBrush(QColor(190, 190, 200))
    p.drawRect(QRectF(24, -2.8, 3, 5.6))
    p.setBrush(QColor(245, 160, 170))
    p.drawRect(QRectF(27, -2.8, 4, 5.6))
    p.restore()


def _brush(p):
    p.save()
    p.translate(3, 29)
    p.rotate(-45)
    p.setPen(QPen(DARK, 0.9))
    path = QPainterPath()
    path.moveTo(0, 0)
    path.quadTo(3, -4.2, 10, -3.2)
    path.lineTo(10, 3.2)
    path.quadTo(3, 4.2, 0, 0)
    p.setBrush(QColor(230, 120, 20))
    p.drawPath(path)
    p.setBrush(QColor(190, 190, 200))
    p.drawRect(QRectF(10, -3.2, 5, 6.4))
    p.setBrush(QColor(150, 95, 45))
    p.drawPolygon(_poly((15, -2.6), (31, -1.6), (31, 1.6), (15, 2.6)))
    p.restore()


def _eraser(p):
    p.save()
    p.translate(16, 16)
    p.rotate(-35)
    p.setPen(QPen(DARK, 1))
    p.setBrush(QColor(245, 150, 165))
    p.drawRoundedRect(QRectF(-12, -7, 15, 14), 2, 2)
    p.setBrush(QColor(80, 140, 220))
    p.drawRoundedRect(QRectF(2, -7, 10, 14), 2, 2)
    p.restore()


def _mark(p, kind, color):
    p.setPen(QPen(DARK, 1))
    if kind == "point":
        p.setBrush(color)
        p.drawEllipse(QPointF(25, 26), 4, 4)
    elif kind == "line":
        p.setPen(QPen(color, 2.4))
        p.drawPolyline(_poly((17, 30), (22, 22), (30, 27)))
    elif kind == "area":
        c = QColor(color)
        c.setAlpha(170)
        p.setBrush(c)
        p.drawPolygon(_poly((18, 30), (30, 30), (24, 19)))


def _make(fn, px=SIZE):
    pm, p = _canvas(px)
    fn(p)
    p.end()
    return pm


def pixmap(name, px=SIZE):
    if name in PENCIL:
        def fn(p):
            _pencil(p, PENCIL[name])
            _mark(p, name, PENCIL[name])
        return _make(fn, px)
    if name == "brush":
        return _make(_brush, px)
    if name == "eraser":
        return _make(_eraser, px)
    if name == "new":
        def fn(p):
            p.setPen(QPen(DARK, 1))
            for i, col in enumerate((QColor(120, 160, 220), QColor(150, 190, 240), QColor(190, 215, 250))):
                p.setBrush(col)
                p.drawPolygon(_poly((4, 22 - i * 6), (16, 28 - i * 6), (28, 22 - i * 6), (16, 16 - i * 6)))
            p.setBrush(QColor(40, 170, 70))
            p.setPen(QPen(Qt.white, 1))
            p.drawEllipse(QPointF(25, 7), 6.5, 6.5)
            p.setPen(QPen(Qt.white, 2.2))
            p.drawLine(QPointF(25, 3.5), QPointF(25, 10.5))
            p.drawLine(QPointF(21.5, 7), QPointF(28.5, 7))
        return _make(fn, px)
    if name == "svg":
        def fn(p):
            p.setPen(QPen(DARK, 1))
            p.setBrush(QColor(250, 250, 250))
            p.drawPolygon(_poly((6, 3), (21, 3), (27, 9), (27, 29), (6, 29)))
            p.setBrush(QColor(255, 170, 40))
            p.drawRect(QRectF(3, 14, 26, 10))
            p.setPen(QPen(Qt.white))
            p.setFont(QFont("Arial", 7, QFont.Bold))
            p.drawText(QRectF(3, 14, 26, 10), Qt.AlignCenter, "SVG")
        return _make(fn, px)
    if name == "table":
        def fn(p):
            p.setPen(QPen(DARK, 1.2))
            p.setBrush(QColor(250, 250, 250))
            p.drawRect(QRectF(4, 6, 24, 20))
            p.setBrush(QColor(170, 200, 240))
            p.drawRect(QRectF(4, 6, 24, 5))
            for x in (12, 20):
                p.drawLine(QPointF(x, 6), QPointF(x, 26))
            for y in (16, 21):
                p.drawLine(QPointF(4, y), QPointF(28, y))
        return _make(fn, px)
    raise KeyError(name)


def icon(name):
    """Multi-resolution icon: each size is drawn natively, with no blurry rescaling."""
    ic = QIcon()
    for px in (16, 20, 24, 32, 48, 64, 128):
        ic.addPixmap(pixmap(name, px))
    return ic


def cursor(name):
    if name in PENCIL:
        pm = _make(lambda p: _pencil(p, PENCIL[name]))
        return QCursor(pm, 3, 29)
    if name == "brush":
        return QCursor(pixmap("brush"), 3, 29)
    if name == "eraser":
        return QCursor(pixmap("eraser"), 16, 16)
    raise KeyError(name)
