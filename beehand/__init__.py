def classFactory(iface):
    from .plugin import BeeHandPlugin
    return BeeHandPlugin(iface)
