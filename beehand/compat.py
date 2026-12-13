"""Small helpers to handle new/legacy PyQGIS enums."""
from qgis.core import QgsSymbolLayer


def pick(*getters):
    for g in getters:
        try:
            return g()
        except AttributeError:
            continue
    raise AttributeError("Enum not available in this QGIS version")


def sl_prop(name):
    try:
        return getattr(QgsSymbolLayer.Property, name)
    except AttributeError:
        return getattr(QgsSymbolLayer, "Property" + name)
