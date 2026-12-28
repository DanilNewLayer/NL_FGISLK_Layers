# -*- coding: utf-8 -*-
"""Сборка векторных слоёв QGIS из GeoJSON WFS ФГИС ЛК."""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Tuple

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsFeature,
    QgsFields,
    QgsGeometry,
    QgsJsonUtils,
    QgsMemoryProviderUtils,
    QgsMessageLog,
    QgsPalLayerSettings,
    QgsProject,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
    QgsWkbTypes,
)
from qgis.PyQt.QtGui import QColor, QFont

from .catalog import Layer
from .config import PLUGIN_NAME

SOURCE_CRS = "EPSG:4087"
TARGET_CRS = "EPSG:3857"
# Портал помечает ответ EPSG:4087, но его координаты соответствуют
# сферической Equidistant Cylindrical радиуса 6378137 м. В PROJ 9.8+
# встроенный EPSG:4087 считается по эллипсоиду, поэтому для исходных
# координат нужна явная сферическая проекция.
PORTAL_SOURCE_PROJ = (
    "+proj=eqc +lat_ts=0 +lat_0=0 +lon_0=0 +x_0=0 +y_0=0 "
    "+R=6378137 +units=m +no_defs +type=crs"
)


def portal_source_crs() -> QgsCoordinateReferenceSystem:
    """Возвращает сферическую СК, в которой портал отдаёт геометрию WFS."""
    crs = QgsCoordinateReferenceSystem.fromProj(PORTAL_SOURCE_PROJ)
    if not crs.isValid():
        raise RuntimeError("не удалось создать СК ответа портала")
    return crs


def geometry_family(geometry: dict) -> str:
    geom_type = str((geometry or {}).get("type") or "")
    if geom_type in ("Polygon", "MultiPolygon"):
        return "polygon"
    if geom_type in ("LineString", "MultiLineString"):
        return "line"
    if geom_type in ("Point", "MultiPoint"):
        return "point"
    return ""


def feature_family(feature: dict) -> str:
    return geometry_family(feature.get("geometry") or {})


def _geometry_from_json(geometry: dict) -> QgsGeometry:
    raw = json.dumps(geometry, ensure_ascii=False)
    try:
        return QgsJsonUtils.geometryFromGeoJson(raw)
    except AttributeError:
        # QGIS < 3.36
        feature = {
            "type": "Feature",
            "geometry": geometry,
            "properties": {},
        }
        parsed = QgsJsonUtils.stringToFeatureList(
            json.dumps(feature, ensure_ascii=False)
        )
        return parsed[0].geometry() if parsed else QgsGeometry()


def _field_type(values) -> int:
    from qgis.PyQt.QtCore import QVariant

    non_null = [value for value in values if value is not None]
    if non_null and all(isinstance(value, bool) for value in non_null):
        return QVariant.Bool
    if non_null and all(
        isinstance(value, int) and not isinstance(value, bool)
        for value in non_null
    ):
        return QVariant.LongLong
    if non_null and all(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        for value in non_null
    ):
        return QVariant.Double
    return QVariant.String


def _collect_properties(features: List[dict]) -> List[str]:
    keys: List[str] = []
    for feature in features:
        for key in (feature.get("properties") or {}):
            if key not in keys:
                keys.append(key)
    return keys


def _build_fields(features: List[dict], layer: Layer) -> QgsFields:
    from qgis.core import QgsField
    from qgis.PyQt.QtCore import QVariant

    fields = QgsFields()
    props = _collect_properties(features)
    if "tree_species" in props:
        props.remove("tree_species")
        position = props.index("label_name") + 1 if "label_name" in props else 0
        props.insert(position, "tree_species")
    reserved = {
        "wfs_id",
        "layer_name",
        "layer_title",
        "source_crs",
        "source_x",
        "source_y",
    }
    for key in props:
        if key in reserved:
            continue
        values = [
            (feature.get("properties") or {}).get(key)
            for feature in features
        ]
        fields.append(QgsField(str(key), _field_type(values)))
    fields.append(QgsField("wfs_id", QVariant.String))
    fields.append(QgsField("layer_name", QVariant.String))
    fields.append(QgsField("layer_title", QVariant.String))
    fields.append(QgsField("source_crs", QVariant.String))
    fields.append(QgsField("source_x", QVariant.Double))
    fields.append(QgsField("source_y", QVariant.Double))
    return fields


def _wkb_type(family: str):
    return {
        "polygon": QgsWkbTypes.Type.MultiPolygon,
        "line": QgsWkbTypes.Type.MultiLineString,
        "point": QgsWkbTypes.Type.MultiPoint,
    }[family]


def _style_for(layer: Layer, family: str) -> Tuple[str, str, int]:
    """Возвращает цвет заливки/маркера, цвет обводки и ширину."""
    title = layer.title.lower()
    if "пожар" in title:
        return "#d32f2f", "#8e0000", 95
    if "дорог" in title:
        return "#8d6e63", "#5d4037", 120
    if "лесосек" in title or "рубк" in title or "руб" in title:
        return "#ef6c00", "#b53d00", 90
    if "защит" in title or "особо" in title or "зоуит" in title:
        return "#1b5e20", "#0d3d12", 80
    if "фотофиксац" in title:
        return "#6a1b9a", "#4a148c", 85
    return "#2e7d32", "#1b5e20", 75


def _apply_style(vector: QgsVectorLayer, layer: Layer, family: str) -> None:
    from qgis.core import QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol

    color, outline, alpha = _style_for(layer, family)
    fill = QColor(color)
    fill.setAlpha(alpha)
    if family == "polygon":
        symbol = QgsFillSymbol.createSimple(
            {
                "color": fill.name(QColor.NameFormat.HexArgb),
                "outline_color": outline,
                "outline_width": "0.26",
                "outline_style": "solid",
            }
        )
    elif family == "line":
        symbol = QgsLineSymbol.createSimple(
            {"color": outline, "width": "0.5", "line_style": "solid"}
        )
    else:
        symbol = QgsMarkerSymbol.createSimple(
            {
                "name": "circle",
                "color": fill.name(QColor.NameFormat.HexArgb),
                "outline_color": outline,
                "outline_width": "0.2",
                "size": "2.2",
            }
        )
    vector.renderer().setSymbol(symbol)


def _apply_labels(vector: QgsVectorLayer, layer: Layer, fields: QgsFields,
                  family: str) -> None:
    if not layer.has_labels or "label_name" not in fields.names():
        return
    settings = QgsPalLayerSettings()
    settings.fieldName = "label_name"
    settings.isExpression = False
    settings.displayAll = False
    settings.obstacle = True
    settings.priority = 5
    settings.placement = (
        QgsPalLayerSettings.Placement.AroundPoint
        if family == "point"
        else QgsPalLayerSettings.Placement.OverPoint
    )
    text_format = QgsTextFormat()
    text_format.setFont(QFont("Arial", 8))
    text_format.setSize(8)
    text_format.setColor(QColor("#1f2d1f"))
    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(1.0)
    buffer.setColor(QColor("#ffffff"))
    text_format.setBuffer(buffer)
    settings.setFormat(text_format)
    vector.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    vector.setLabelsEnabled(True)


def build_vector_layers(layer: Layer, features: List[dict]
                        ) -> List[QgsVectorLayer]:
    groups: Dict[str, List[dict]] = {"polygon": [], "line": [], "point": []}
    for feature in features:
        family = feature_family(feature)
        if family:
            groups[family].append(feature)

    result: List[QgsVectorLayer] = []
    skipped = 0
    multi = sum(1 for family, items in groups.items() if items) > 1
    source = portal_source_crs()
    target = QgsCoordinateReferenceSystem(TARGET_CRS)
    transform = QgsCoordinateTransform(source, target, QgsProject.instance())

    for family in ("polygon", "line", "point"):
        items = groups[family]
        if not items:
            continue
        fields = _build_fields(items, layer)
        suffix = ""
        if multi:
            suffix = {"polygon": " — полигоны",
                      "line": " — линии",
                      "point": " — точки"}[family]
        name = f"{layer.title} — охват{suffix}"
        vector = QgsMemoryProviderUtils.createMemoryLayer(
            name, fields, _wkb_type(family), target, False
        )
        if vector is None:
            continue
        out_features = []
        for item in items:
            original = _geometry_from_json(item.get("geometry") or {})
            if original.isNull() or original.isEmpty():
                continue
            # Берём координату представительной точки до пересчёта:
            # для точечного объекта это его X/Y, для линии или полигона —
            # координаты центроида исходной геометрии.
            original_centroid = original.centroid()
            original_point = original_centroid.asPoint()
            source_x = (
                original_point.x() if not original_centroid.isEmpty() else None
            )
            source_y = (
                original_point.y() if not original_centroid.isEmpty() else None
            )
            geometry = QgsGeometry(original)
            try:
                geometry.transform(transform)
            except QgsCsException:
                reprojected = False
            else:
                reprojected = True
            if not reprojected:
                skipped += 1
                continue
            if family == "polygon" and geometry.isMultipart() is False:
                geometry.convertToMultiType()
            feature = QgsFeature(fields)
            feature.setGeometry(geometry)
            props = item.get("properties") or {}
            for key in fields.names():
                if key == "wfs_id":
                    value = item.get("id")
                elif key == "layer_name":
                    value = layer.name
                elif key == "layer_title":
                    value = layer.title
                elif key == "source_crs":
                    value = SOURCE_CRS
                elif key == "source_x":
                    value = source_x
                elif key == "source_y":
                    value = source_y
                else:
                    value = props.get(key)
                feature.setAttribute(key, value)
            out_features.append(feature)
        if not out_features:
            continue
        vector.dataProvider().addFeatures(out_features)
        vector.updateExtents()
        vector.setCustomProperty("fgislk_source_layer", layer.name)
        vector.setCustomProperty("fgislk_extent_layer", True)
        if "tree_species" in fields.names():
            alias_index = vector.fields().indexOf("tree_species")
            if alias_index >= 0:
                vector.setFieldAlias(alias_index, "Species composition")
        _apply_style(vector, layer, family)
        _apply_labels(vector, layer, fields, family)
        result.append(vector)
    if skipped:
        QgsMessageLog.logMessage(
            f"{layer.title}: пропущено объектов с ошибкой "
            f"перепроецирования — {skipped}",
            PLUGIN_NAME,
            Qgis.MessageLevel.Warning,
        )
    return result
