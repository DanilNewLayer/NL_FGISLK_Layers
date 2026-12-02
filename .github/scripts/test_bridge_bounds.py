#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тесты правки охватов слоёв в WMS-мосте NL_FGISLK_Layers.

Запуск из корня плагина:
    python .github/scripts/test_bridge_bounds.py
Без обращений к сети:
    SKIP_NET=1 python .github/scripts/test_bridge_bounds.py
"""
from __future__ import annotations

import importlib.util
import os
import re
import sys
import unittest
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

PLUGIN_ROOT = Path(__file__).resolve().parents[2]


def _load_bridge():
    """Загружает bridge.py по пути: пакет тянет QGIS, а мост — нет."""
    spec = importlib.util.spec_from_file_location(
        "fgislk_bridge", PLUGIN_ROOT / "bridge.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["fgislk_bridge"] = module
    spec.loader.exec_module(module)
    return module


br = _load_bridge()
WMS_NS = "http://www.opengis.net/wms"
W = "{%s}" % WMS_NS
NET = os.environ.get("SKIP_NET") != "1"


def sample_caps(**kwargs) -> bytes:
    """Минимальный GetCapabilities 1.3.0 с заданным охватом слоя."""
    box = kwargs.get("ex", (-180.0, 180.0, -90.0, 90.0))
    bb = kwargs.get("bb",
                    '<BoundingBox CRS="CRS:84" minx="-180" miny="-90"'
                    ' maxx="180" maxy="90"/>')
    latlon = kwargs.get("latlon", "")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<WMS_Capabilities version="1.3.0" xmlns="%s">'
        "<Capability><Layer><Name>ROOT</Name>"
        "<EX_GeographicBoundingBox>"
        "<westBoundLongitude>%s</westBoundLongitude>"
        "<eastBoundLongitude>%s</eastBoundLongitude>"
        "<southBoundLatitude>%s</southBoundLatitude>"
        "<northBoundLatitude>%s</northBoundLatitude>"
        "</EX_GeographicBoundingBox>%s%s"
        "<Layer><Name>FOREST_LAYERS:TEST</Name>"
        "<Style><Name>FOREST_LAYERS:TEST</Name></Style>"
        "<EX_GeographicBoundingBox>"
        "<westBoundLongitude>%s</westBoundLongitude>"
        "<eastBoundLongitude>%s</eastBoundLongitude>"
        "<southBoundLatitude>%s</southBoundLatitude>"
        "<northBoundLatitude>%s</northBoundLatitude>"
        "</EX_GeographicBoundingBox>%s"
        "</Layer></Layer></Capability></WMS_Capabilities>"
        % (WMS_NS, box[0], box[1], box[2], box[3], bb, latlon,
           box[0], box[1], box[2], box[3], bb)
    ).encode("utf-8")


def ex_boxes(xml: bytes):
    """Охваты в порядке (minx, miny, maxx, maxy), как в BoundingBox."""
    root = ET.fromstring(xml)
    out = []
    for el in root.iter(W + "EX_GeographicBoundingBox"):
        values = {child.tag.split("}")[-1]: float(child.text) for child in el}
        out.append((values["westBoundLongitude"], values["southBoundLatitude"],
                    values["eastBoundLongitude"], values["northBoundLatitude"]))
    return out


class ExpandBoundsTests(unittest.TestCase):
    def test_single_object_bbox_becomes_world(self):
        caps = sample_caps(ex=(57.77, 59.48, 59.90, 61.03)).decode("utf-8")
        for box in ex_boxes(br._expand_layer_bounds(caps).encode("utf-8")):
            self.assertEqual(box, br.GEO_WORLD)

    def test_degenerate_null_island_bbox_becomes_world(self):
        caps = sample_caps(ex=(0.0, 8.98e-06, 0.0, 8.98e-06)).decode("utf-8")
        for box in ex_boxes(br._expand_layer_bounds(caps).encode("utf-8")):
            self.assertEqual(box, br.GEO_WORLD)

    def test_bounding_boxes_by_crs(self):
        bb = ('<BoundingBox CRS="CRS:84" minx="1" miny="2" maxx="3" maxy="4"/>'
              '<BoundingBox CRS="EPSG:4087" minx="1" miny="2" maxx="3" maxy="4"/>'
              '<BoundingBox CRS="EPSG:3857" minx="1" miny="2" maxx="3" maxy="4"/>'
              '<BoundingBox CRS="EPSG:3395" minx="1" miny="2" maxx="3" maxy="4"/>')
        out = br._expand_layer_bounds(sample_caps(bb=bb).decode("utf-8"))
        found = re.findall(r'<BoundingBox CRS="([^"]+)" minx="([^"]+)"'
                           r' miny="([^"]+)" maxx="([^"]+)" maxy="([^"]+)"', out)
        got = {crs: (float(a), float(b), float(c), float(d))
               for crs, a, b, c, d in found}
        self.assertEqual(got["CRS:84"], br.GEO_WORLD)
        self.assertEqual(got["EPSG:4087"],
                         (-br.WORLD_M, -br.WORLD_M, br.WORLD_M, br.WORLD_M))
        self.assertEqual(got["EPSG:3857"],
                         (-br.WORLD_M, -br.WORLD_M, br.WORLD_M, br.WORLD_M))
        self.assertEqual(got["EPSG:3395"], (1.0, 2.0, 3.0, 4.0))

    def test_wms_111_latlon_and_srs(self):
        caps = ('<WMT_MS_Capabilities version="1.1.1" xmlns="%s"><Capability>'
                "<Layer><Name>A</Name>"
                '<LatLonBoundingBox minx="1" miny="2" maxx="3" maxy="4"/>'
                '<BoundingBox SRS="EPSG:4087" minx="1" miny="2" maxx="3"'
                ' maxy="4"/></Layer></Capability></WMT_MS_Capabilities>' % WMS_NS)
        out = br._expand_layer_bounds(caps)
        self.assertIn('<LatLonBoundingBox minx="-180"', out)
        self.assertIn('SRS="EPSG:4087" minx="-20037508.342789244"', out)

    def test_rest_of_document_untouched(self):
        caps = sample_caps(ex=(1.0, 2.0, 3.0, 4.0)).decode("utf-8")
        out = br._expand_layer_bounds(caps)

        def strip(text):
            text = re.sub(r"<EX_GeographicBoundingBox>.*?"
                          r"</EX_GeographicBoundingBox>", "", text, flags=re.S)
            return re.sub(r"<BoundingBox\s[^>]*/>", "", text)

        self.assertEqual(strip(caps), strip(out))
        self.assertIn("<Style><Name>FOREST_LAYERS:TEST</Name></Style>", out)

    def test_idempotent(self):
        caps = sample_caps(ex=(1.0, 2.0, 3.0, 4.0)).decode("utf-8")
        once = br._expand_layer_bounds(caps)
        self.assertEqual(once, br._expand_layer_bounds(once))


class RewriteTests(unittest.TestCase):
    def test_legend_and_upstream_urls(self):
        text = ('<OnlineResource xlink:href="https://pub.fgislk.gov.ru:443/'
                'plk/geoservermaster/geoserver/ows"/>'
                '<b>https://pub.fgislk.gov.ru/map/geo/geoserver/wms</b>')
        out = br._rewrite(text.encode(), "http://127.0.0.1:8897/fgis").decode()
        self.assertNotIn("pub.fgislk.gov.ru", out)
        self.assertIn("http://127.0.0.1:8897/fgis/wms", out)

    def test_bounds_expanded_through_rewrite(self):
        caps = sample_caps(ex=(57.77, 59.48, 59.90, 61.03))
        out = br._rewrite(caps, "http://127.0.0.1:1/fgis")
        self.assertEqual(ex_boxes(out)[0], br.GEO_WORLD)

    def test_plain_text_passthrough(self):
        # JSON/текст без тегов capabilities возвращается как есть
        self.assertEqual(br._rewrite(b'{"a": 1}', "http://x"), b'{"a": 1}')

    def test_cp1251_fallback(self):
        text = "<WMS_Capabilities><Title>Лес</Title></WMS_Capabilities>"
        out = br._rewrite(text.encode("cp1251"), "http://x")
        self.assertIn("Лес", out.decode("utf-8"))


@unittest.skipUnless(NET, "network disabled")
class LiveCapabilitiesTests(unittest.TestCase):
    def test_live_capabilities_have_no_tiny_boxes(self):
        import requests
        import urllib3
        urllib3.disable_warnings()
        r = requests.get(br.UPSTREAM + "/wms", params={
            "service": "WMS", "request": "GetCapabilities", "version": "1.3.0"},
            headers={"User-Agent": br.DEFAULT_UA,
                     "Referer": "https://pub.fgislk.gov.ru/map/"},
            timeout=90, verify=False)
        self.assertEqual(r.status_code, 200)
        out = br._rewrite(r.content, "http://127.0.0.1:9999/fgis")
        root = ET.fromstring(out)
        self.assertGreater(len(list(root.iter(W + "Layer"))), 50)
        for box in ex_boxes(out):
            self.assertEqual(box, br.GEO_WORLD)
        self.assertNotIn(b"pub.fgislk.gov.ru", out)


@unittest.skipUnless(NET, "network disabled")
class LiveBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import requests
        cls.server = br.BridgeServer(port=br.free_port(9601)).start()
        cls.session = requests.Session()
        cls.session.trust_env = False

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def test_capabilities_served_with_world_bounds(self):
        r = self.session.get(self.server.wms_url(), params={
            "service": "WMS", "request": "GetCapabilities",
            "version": "1.3.0"}, timeout=90)
        self.assertEqual(r.status_code, 200)
        for box in ex_boxes(r.content):
            self.assertEqual(box, br.GEO_WORLD)
        self.assertIn(self.server.mount_url, r.text)

    def test_getmap_every_crs(self):
        from PIL import Image
        cases = {
            "EPSG:3857": "6456530,8399737,6501058,8466834",
            "EPSG:3395": "6456530,8399737,6501058,8466834",
            "EPSG:4326": "57.9,59.9,58.1,60.1",
            "EPSG:4087": "6446000,6670000,6451000,6675000",
        }
        for crs, bbox in cases.items():
            with self.subTest(crs=crs):
                r = self.session.get(self.server.mount_url + "/wms", params={
                    "service": "WMS", "request": "GetMap", "version": "1.3.0",
                    "layers": "FOREST_LAYERS:FORESTRY",
                    "styles": "FOREST_LAYERS:FORESTRY",
                    "format": "image/png", "transparent": "true",
                    "width": "256", "height": "256",
                    "crs": crs, "bbox": bbox}, timeout=90)
                self.assertEqual(r.status_code, 200)
                self.assertTrue(
                    r.headers.get("Content-Type", "").startswith("image/"))
                im = Image.open(BytesIO(r.content)).convert("RGBA")
                painted = sum(1 for p in im.split()[3].getdata() if p)
                self.assertGreater(painted, 0, "пустое изображение: %s" % crs)

    def test_tile_proxy_still_works(self):
        r = self.session.get(
            self.server.mount_url + "/tiles/eeko-topo/10/618/327.png", timeout=90)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content[:4], b"\x89PNG")

    def test_unknown_tile_key_404(self):
        r = self.session.get(
            self.server.mount_url + "/tiles/nope/1/1/1.png", timeout=30)
        self.assertEqual(r.status_code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
