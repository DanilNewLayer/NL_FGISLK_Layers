# -*- coding: utf-8 -*-
"""Константы плагина NL_FGISLK_Layers."""

from __future__ import annotations

PLUGIN_NAME = "NL_FGISLK_Layers"
PLUGIN_VERSION = "1.1.0"
PLUGIN_TITLE = "Слои ФГИС ЛК"

MENU_NAME = "&Модули newlayer.ru"
GROUP_NAME = "ФГИС ЛК"
BASEMAP_GROUP = "Картографические основы ЕЭКО"
EXTENT_GROUP = "ФГИС ЛК — по охвату"
PREFIX = "nl_fgislk_layers"

HOMEPAGE = "https://github.com/DanilNewLayer/NL_FGISLK_Layers#readme"
BRAND_URL = "https://newlayer.ru/"
REPOSITORY = "https://github.com/DanilNewLayer/NL_FGISLK_Layers"
TRACKER = "https://github.com/DanilNewLayer/NL_FGISLK_Layers/issues"
SITE_URL = "https://pub.fgislk.gov.ru/map/"

FOOTER_TEXT = "разработано в градостроительной мастерской «Новый слой»"

# Локальный WMS-мост: браузерный User-Agent и обход сертификата сайта.
BRIDGE_PORT = 8897
REQUEST_TIMEOUT = 45

# WMS-запросы к GeoServer.
WMS_VERSION = "1.3.0"
WMS_CRS = "EPSG:3857"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
