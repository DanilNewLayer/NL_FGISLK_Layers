#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Регрессионные тесты пересчёта геометрии векторных слоёв ФГИС ЛК.

Запуск из корня плагина с Python, в котором доступен qgis.core:
    python .github/scripts/test_vector_coords.py
На Windows:
    "C:\\Program Files\\QGIS 3.44.14\\bin\\python-qgis-ltr.bat"
        .github/scripts/test_vector_coords.py
Тесты не обращаются к сети: ответ портала сохранён в fixtures.
"""
from __future__ import annotations

import importlib
import importlib.util
import json
import sys
import unittest
from pathlib import Path

from qgis.core import QgsApplication, QgsGeometry

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
FIXTURE = (
    PLUGIN_ROOT
    / ".github"
    / "scripts"
    / "fixtures"
    / "TAXATION_PIECE_42873599_4087_to_3857.json"
)


def load_plugin_package():
    """Загружает исходники из репозитория, не устанавливая плагин."""
    package = "nl_fgislk_repo_tests"
    if package not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            package,
            PLUGIN_ROOT / "__init__.py",
            submodule_search_locations=[str(PLUGIN_ROOT)],
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[package] = module
        spec.loader.exec_module(module)
    return (
        importlib.import_module(package + ".catalog"),
        importlib.import_module(package + ".vector_builder"),
    )


class VectorCoordinatesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QgsApplication([], False)
        cls.app.initQgis()
        cls.catalog, cls.builder = load_plugin_package()
        cls.fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.taxation_layer = cls.catalog.LAYER_BY_NAME[
            "FOREST_LAYERS:TAXATION_PIECE"
        ]

    @classmethod
    def tearDownClass(cls):
        cls.app.exitQgis()

    def _build_taxation_layer(self, properties=None):
        feature = {
            "type": "Feature",
            "id": self.fixture["id"],
            "geometry": self.fixture["raw_geometry"],
            "properties": properties or self.fixture["properties"],
        }
        layers = self.builder.build_vector_layers(
            self.taxation_layer, [feature]
        )
        self.assertEqual(len(layers), 1)
        return layers[0]

    def test_source_crs_is_explicit_spherical_eqc(self):
        source = self.builder.portal_source_crs()
        self.assertTrue(source.isValid())
        self.assertIn("+proj=eqc", source.toProj())
        self.assertIn("+R=6378137", source.toProj())
        self.assertNotIn("+ellps=WGS84", source.toProj())

    def test_polygon_matches_portal_explicit_3857_on_every_vertex(self):
        vector = self._build_taxation_layer()
        self.assertEqual(vector.crs().authid(), "EPSG:3857")
        self.assertEqual(vector.featureCount(), 1)
        feature = next(vector.getFeatures())

        expected = self.builder._geometry_from_json(
            self.fixture["portal_3857_geometry"]
        )
        expected.convertToMultiType()
        actual = QgsGeometry(feature.geometry())

        # Ответ с явным srsName портала округлён до 0,0001 м; наша
        # геометрия точнее. Поэтому сверяем расстояние Хаусдорфа.
        self.assertLess(actual.hausdorffDistance(expected), 0.001)
        self.assertEqual(
            actual.constGet().nCoordinates(),
            expected.constGet().nCoordinates(),
        )
        bbox = actual.boundingBox()
        expected_bbox = self.fixture["response_bbox_3857"]
        for got, want in zip(
            (
                bbox.xMinimum(),
                bbox.yMinimum(),
                bbox.xMaximum(),
                bbox.yMaximum(),
            ),
            expected_bbox,
        ):
            self.assertAlmostEqual(got, want, delta=0.001)

    def test_original_crs_and_xy_are_stored_as_attributes(self):
        vector = self._build_taxation_layer()
        names = vector.fields().names()
        for name in ("source_crs", "source_x", "source_y"):
            self.assertIn(name, names)
        feature = next(vector.getFeatures())
        self.assertEqual(feature["source_crs"], "EPSG:4087")
        # Центроид исходной геометрии в системе портала — до пересчёта.
        self.assertAlmostEqual(
            feature["source_x"], 4199917.1768191615, delta=0.001
        )
        self.assertAlmostEqual(
            feature["source_y"], 6160357.856799093, delta=0.001
        )
        # Это исходные метры портала, а не координаты уже в EPSG:3857.
        self.assertLess(feature["source_y"], 7000000.0)
        geometry = QgsGeometry(feature.geometry())
        self.assertGreater(geometry.centroid().asPoint().y(), 7000000.0)

    def test_server_properties_cannot_overwrite_service_fields(self):
        properties = dict(self.fixture["properties"])
        properties.update(
            {
                "source_crs": "EPSG:0",
                "source_x": -1,
                "source_y": -1,
            }
        )
        vector = self._build_taxation_layer(properties)
        feature = next(vector.getFeatures())
        self.assertEqual(feature["source_crs"], "EPSG:4087")
        self.assertAlmostEqual(
            feature["source_x"], 4199917.1768191615, delta=0.001
        )
        self.assertAlmostEqual(
            feature["source_y"], 6160357.856799093, delta=0.001
        )

    def test_point_original_xy_are_exact_source_coordinates(self):
        layer = self.catalog.Layer(
            "FOREST_LAYERS:OTHER_OBJECT",
            "Точечный объект",
            "POINT",
        )
        raw_x, raw_y = 4200033.4023, 6160348.8684
        feature = {
            "type": "Feature",
            "id": "TEST.POINT.1",
            "geometry": {"type": "Point", "coordinates": [raw_x, raw_y]},
            "properties": {"label_name": "1"},
        }
        layers = self.builder.build_vector_layers(layer, [feature])
        self.assertEqual(len(layers), 1)
        result = next(layers[0].getFeatures())
        self.assertEqual(layers[0].crs().authid(), "EPSG:3857")
        self.assertEqual(result["source_x"], raw_x)
        self.assertEqual(result["source_y"], raw_y)
        point = QgsGeometry(result.geometry()).centroid().asPoint()
        self.assertAlmostEqual(point.x(), raw_x, delta=0.001)
        self.assertAlmostEqual(point.y(), 7428008.608823, delta=0.001)


if __name__ == "__main__":
    unittest.main(verbosity=2)
