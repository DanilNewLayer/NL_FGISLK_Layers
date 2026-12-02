# -*- coding: utf-8 -*-
"""Создание WMS-слоёв ФГИС ЛК и основ ЕЭКО."""

from __future__ import annotations

from typing import Dict, Optional

from qgis.core import (
    QgsLayerTreeGroup,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
)

from . import config
from .catalog import Basemap, Layer

WORLD_3857 = QgsRectangle(-20037508, -20037508, 20037508, 20037508)


def unique_layer_name(base: str) -> str:
    project = QgsProject.instance()
    existing = {layer.name() for layer in project.mapLayers().values()}
    if base not in existing:
        return base
    index = 2
    while f"{base} ({index})" in existing:
        index += 1
    return f"{base} ({index})"


def prepare_groups(titles):
    root = QgsProject.instance().layerTreeRoot()
    group = root.findGroup(config.GROUP_NAME)
    if group is None:
        group = root.insertGroup(0, config.GROUP_NAME)
    subgroups: Dict[str, QgsLayerTreeGroup] = {}
    for title in titles:
        subgroup = group.findGroup(title)
        if subgroup is None:
            subgroup = group.addGroup(title)
        subgroups[title] = subgroup
    return group, subgroups


def _wms_uri(bridge_url: str, layer: Layer, style: str) -> str:
    return (
        f"url={bridge_url}&layers={layer.name}&styles={style}"
        "&format=image/png&crs=EPSG:3857&dpiMode=7&featureCount=10"
        "&transparent=true"
    )


def create_wms_layer(layer: Layer, bridge_url: str, labels: bool = False
                     ) -> Optional[QgsRasterLayer]:
    style = layer.label_style if labels else layer.style
    if not style:
        return None
    suffix = " — подписи" if labels else ""
    name = unique_layer_name(f"{layer.title}{suffix}")
    raster = QgsRasterLayer(_wms_uri(bridge_url, layer, style), name, "wms")
    if not raster.isValid():
        return None
    # Мост уже расширяет охваты слоёв в GetCapabilities до мировых
    # (см. bridge._expand_layer_bounds). Здесь остаётся страховка: при CRS
    # проекта, отличном от EPSG:3857, QGIS иначе не шлёт GetMap вообще.
    raster.setExtent(WORLD_3857)
    raster.setScaleBasedVisibility(False)
    raster.setCustomProperty("fgislk_layer", layer.name)
    raster.setCustomProperty("fgislk_labels", labels)
    if layer.max_scale:
        raster.setCustomProperty("fgislk_max_scale", layer.max_scale)
    return raster


def add_wms_layer(raster: QgsRasterLayer, group: QgsLayerTreeGroup,
                  index: int) -> None:
    QgsProject.instance().addMapLayer(raster, False)
    group.insertLayer(index, raster)


def prepare_basemap_group() -> QgsLayerTreeGroup:
    root = QgsProject.instance().layerTreeRoot()
    group = root.findGroup(config.BASEMAP_GROUP)
    if group is None:
        group = root.addGroup(config.BASEMAP_GROUP)
    return group


def create_basemap_layer(basemap: Basemap, bridge_url: str
                         ) -> Optional[QgsRasterLayer]:
    url = (
        f"{bridge_url}/tiles/{basemap.key}/{{z}}/{{x}}/{{y}}.png"
    )
    uri = f"type=xyz&url={url}&zmin=0&zmax={basemap.max_zoom}"
    raster = QgsRasterLayer(uri, unique_layer_name(basemap.title), "wms")
    if not raster.isValid():
        return None
    raster.setCustomProperty("fgislk_basemap", basemap.key)
    return raster


def add_basemap_layer(raster: QgsRasterLayer, group: QgsLayerTreeGroup) -> None:
    QgsProject.instance().addMapLayer(raster, False)
    group.addLayer(raster)
