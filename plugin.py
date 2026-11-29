# -*- coding: utf-8 -*-
"""Точка входа плагина NL_FGISLK_Layers."""

from __future__ import annotations

import os

from qgis.core import QgsMessageLog, Qgis
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from . import config
from .bridge import BridgeServer, free_port
from .dialog import FgislkLayersDialog


class FgislkLayersPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None
        self.bridge = None
        self._menu = None

    def initGui(self):  # noqa: N802
        icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()
        self.action = QAction(icon, config.PLUGIN_TITLE, self.iface.mainWindow())
        self.action.setToolTip(
            "Лесные слои публичной карты ФГИС ЛК и основы ЕЭКО"
        )
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu(config.MENU_NAME, self.action)
        self.iface.addToolBarIcon(self.action)
        self._start_bridge()

    def _start_bridge(self):
        try:
            port = free_port(config.BRIDGE_PORT)
            self.bridge = BridgeServer(port=port).start()
        except (OSError, RuntimeError) as exc:
            self.bridge = None
            QgsMessageLog.logMessage(
                f"Не удалось запустить WMS-мост: {exc}",
                config.PLUGIN_NAME,
                Qgis.MessageLevel.Warning,
            )

    def unload(self):
        if self.action is not None:
            self.iface.removePluginMenu(config.MENU_NAME, self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action = None
        if self.dialog is not None:
            self.dialog.close()
            self.dialog = None
        if self.bridge is not None:
            try:
                self.bridge.stop()
            except Exception as exc:  # noqa: BLE001
                QgsMessageLog.logMessage(
                    f"Не удалось остановить WMS-мост: {exc}",
                    config.PLUGIN_NAME,
                    Qgis.MessageLevel.Warning,
                )
            self.bridge = None

    def run(self):
        if self.dialog is None:
            self.dialog = FgislkLayersDialog(self.iface, self.bridge)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()


def classFactory(iface):  # noqa: N802
    return FgislkLayersPlugin(iface)
