# -*- coding: utf-8 -*-
"""NL_FGISLK_Layers — лесные слои публичной карты ФГИС ЛК."""


def classFactory(iface):  # noqa: N802
    from .plugin import FgislkLayersPlugin

    return FgislkLayersPlugin(iface)
