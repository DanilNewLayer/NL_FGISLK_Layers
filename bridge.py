# -*- coding: utf-8 -*-
"""Локальный WMS-мост для публичной карты ФГИС ЛК.

Зачем мост:
* GeoServer `pub.fgislk.gov.ru` отдаёт 403, если в User-Agent есть «QGIS»;
* сертификат сайта выдан Russian Trusted Sub CA и может отсутствовать
  в хранилище QGIS/Windows.

Мост слушает 127.0.0.1, проксирует WMS с браузерным User-Agent, проверяет
TLS и только при неизвестном центре сертификации откатывается на резервный
контекст (публичные слои только читаются), а в GetCapabilities переписывает
абсолютные ссылки на локальный адрес.
"""

from __future__ import annotations

import gzip
import http.server
import logging
import re
import socket
import ssl
import threading
import urllib.error
import urllib.request

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
UPSTREAM = "https://pub.fgislk.gov.ru/map/geo/geoserver"
PREFIX = "/fgis"
TILE_SOURCES = {
    "eeko-orto": (
        "https://pub.fgislk.gov.ru/plk/mapproxy-eeko/wmts/"
        "eeko-orto/webmercator/{z}/{x}/{y}.png"
    ),
    "eeko-topo": (
        "https://pub.fgislk.gov.ru/plk/mapproxy-eeko/wmts/"
        "eeko-topo/webmercator/{z}/{x}/{y}.png"
    ),
}
_UPSTREAM_RE = re.compile(
    r"https?://pub\.fgislk\.gov\.ru/map/geo/geoserver", re.IGNORECASE
)
_LEGEND_RE = re.compile(
    r"https?://pub\.fgislk\.gov\.ru(?::443)?"
    r"/plk/geoservermaster/geoserver/(?:ows|wms)?",
    re.IGNORECASE,
)
# Охваты слоёв в capabilities приходят неполными (охват одного объекта,
# а иногда и вырожденный 0,0) — см. _expand_layer_bounds.
WORLD_M = 20037508.342789244
GEO_WORLD = (-180.0, -85.05112878, 180.0, 85.05112878)
_EX_BBOX_RE = re.compile(
    r"<EX_GeographicBoundingBox>.*?</EX_GeographicBoundingBox>", re.S
)
_LATLON_RE = re.compile(
    r'<LatLonBoundingBox\s+minx="[^"]*"\s+miny="[^"]*"'
    r'\s+maxx="[^"]*"\s+maxy="[^"]*"\s*/>'
)
_BBOX_RE = re.compile(
    r'<BoundingBox\s+(CRS|SRS)="([^"]+)"\s+minx="[^"]*"\s+miny="[^"]*"'
    r'\s+maxx="[^"]*"\s+maxy="[^"]*"\s*/>'
)
_WORLD_EX = (
    "<EX_GeographicBoundingBox>"
    "<westBoundLongitude>-180</westBoundLongitude>"
    "<eastBoundLongitude>180</eastBoundLongitude>"
    "<southBoundLatitude>-85.05112878</southBoundLatitude>"
    "<northBoundLatitude>85.05112878</northBoundLatitude>"
    "</EX_GeographicBoundingBox>"
)
_WORLD_LATLON = (
    '<LatLonBoundingBox minx="-180" miny="-85.05112878"'
    ' maxx="180" maxy="85.05112878"/>'
)
LOGGER = logging.getLogger(__name__)


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "FgislkBridge/1.0"

    def log_message(self, fmt, *args):  # тишина в консоли QGIS
        return

    def do_GET(self):
        if self._is_tile():
            self._tile("GET")
        else:
            self._proxy("GET")

    def do_HEAD(self):
        if self._is_tile():
            self._tile("HEAD")
        else:
            self._proxy("HEAD")

    def _is_tile(self) -> bool:
        return self.path.startswith(PREFIX + "/tiles/")

    def _open(self, request: urllib.request.Request):
        """Открывает запрос с проверкой TLS и резервным откатом.

        Штатный контекст проверяет сертификат. Если цепочка не сходится
        к известному ЦС (например, Russian Trusted Root CA не установлен
        в хранилище ОС), мост один раз переключается на резервный контекст
        и дальше работает с ним.
        """
        server = self.server
        if server.tls_strict:
            try:
                return server.strict_opener.open(
                    request, timeout=server.timeout
                )
            except urllib.error.URLError as exc:
                if not _is_certificate_error(exc):
                    raise
                server.disable_strict_tls(exc)
        return server.fallback_opener.open(
            request, timeout=server.timeout
        )

    def _tile(self, method: str):
        path = self.path.split("?", 1)[0]
        parts = [part for part in path.split("/") if part]
        # fgis / tiles / <key> / <z> / <x> / <y>.png
        if len(parts) != 6 or parts[0] != PREFIX.strip("/") or parts[1] != "tiles":
            self._send_empty(404)
            return
        key, raw_z, raw_x, raw_y = parts[2], parts[3], parts[4], parts[5]
        template = TILE_SOURCES.get(key)
        if template is None:
            self._send_empty(404)
            return
        y_text, _, extension = raw_y.partition(".")
        if extension != "png":
            self._send_empty(404)
            return
        try:
            z, x, y = int(raw_z), int(raw_x), int(y_text)
        except (TypeError, ValueError):
            self._send_empty(400)
            return
        if z < 0 or z > 22 or x < 0 or y < 0:
            self._send_empty(404)
            return
        url = template.format(z=z, x=x, y=y)
        try:
            request = urllib.request.Request(url)
            request.add_header("User-Agent", DEFAULT_UA)
            request.add_header("Referer", "https://pub.fgislk.gov.ru/map/")
            request.add_header("Accept", "image/png,image/*;q=0.8,*/*;q=0.5")
            with self._open(request) as response:
                data = response.read()
                status = response.status
                headers = response.headers
        except urllib.error.HTTPError as exc:
            self._send_empty(exc.code)
            return
        except Exception:  # noqa: BLE001
            self._send_empty(502)
            return
        self.send_response(status)
        self.send_header("Content-Type", headers.get("Content-Type", "image/png"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "max-age=86400")
        self.send_header("Connection", "close")
        self.end_headers()
        if method != "HEAD":
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return

    def _send_empty(self, status: int):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()

    def _proxy(self, method: str):
        path = self.path
        if path.startswith(PREFIX):
            path = path[len(PREFIX):]
        if not path.startswith("/"):
            path = "/" + path
        url = UPSTREAM + path

        request = urllib.request.Request(url, method=method)
        request.add_header("User-Agent", DEFAULT_UA)
        request.add_header("Referer", "https://pub.fgislk.gov.ru/map/")
        request.add_header("Accept", "*/*")
        request.add_header("Accept-Language", "ru-RU,ru;q=0.9,en;q=0.8")
        request.add_header("Accept-Encoding", "identity")

        try:
            response = self._open(request)
            status = response.status
            headers = response.headers
            data = response.read()
        except urllib.error.HTTPError as exc:
            status = exc.code
            headers = exc.headers
            data = exc.read()
        except Exception as exc:  # noqa: BLE001
            message = f"bridge error: {exc}".encode("utf-8", "replace")
            self.send_response(502)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(message)))
            self.send_header("Connection", "close")
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(message)
            return

        if headers.get("Content-Encoding", "").lower() == "gzip":
            try:
                data = gzip.decompress(data)
            except OSError as exc:
                LOGGER.debug("gzip decompression failed: %s", exc)

        log = self.server.request_log
        log.append((self.path, status, len(data)))
        if len(log) > 200:
            del log[:100]

        content_type = headers.get("Content-Type", "")
        if any(token in content_type.lower() for token in ("xml", "json", "text")):
            data = _rewrite(data, self.server.mount_url)

        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        if method != "HEAD":
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return


def _rewrite(data: bytes, mount_url: str) -> bytes:
    text = None
    for encoding in ("utf-8", "cp1251"):
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            text = None
        else:
            break
    if text is None:
        return data
    text = _LEGEND_RE.sub(mount_url.rstrip("/") + "/wms", text)
    text = _UPSTREAM_RE.sub(mount_url.rstrip("/"), text)
    if "WMS_Capabilities" in text or "WMT_MS_Capabilities" in text:
        text = _expand_layer_bounds(text)
    return text.encode("utf-8")


def _expand_layer_bounds(text: str) -> str:
    """Расширяет охваты слоёв в GetCapabilities до мировых.

    GeoServer портала публикует в capabilities охват одного объекта, а для
    части слоёв — вырожденный охват в точке 0,0. QGIS не отправляет GetMap
    вне охвата из capabilities, если CRS проекта приходится перепроецировать,
    поэтому при CRS проекта, отличном от EPSG:3857, слой молча остаётся
    пустым. Правка охватов в кэпе возвращает рисование при любом CRS.
    """
    text = _EX_BBOX_RE.sub(_WORLD_EX, text)
    text = _LATLON_RE.sub(_WORLD_LATLON, text)
    return _BBOX_RE.sub(_world_bbox, text)


def _world_bbox(match: re.Match) -> str:
    attribute, crs = match.group(1), match.group(2).upper()
    if crs in ("CRS:84", "EPSG:4326"):
        box = GEO_WORLD
    elif crs in ("EPSG:3857", "EPSG:900913", "EPSG:4087"):
        box = (-WORLD_M, -WORLD_M, WORLD_M, WORLD_M)
    else:
        return match.group(0)
    return (
        '<BoundingBox %s="%s" minx="%s" miny="%s" maxx="%s" maxy="%s"/>'
        % (attribute, match.group(2), *box)
    )


def _permissive_context() -> ssl.SSLContext:
    """Резервный TLS-контекст без проверки цепочки и имени хоста."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def _is_certificate_error(exc: urllib.error.URLError) -> bool:
    reason = getattr(exc, "reason", exc)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return True
    return "CERTIFICATE_VERIFY_FAILED" in str(reason)


class BridgeServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, port: int = 8897, host: str = "127.0.0.1",
                 timeout: float = 45.0):
        super().__init__((host, port), _Handler)
        self.timeout = timeout
        self._tls_lock = threading.Lock()
        self.tls_strict = True
        self.strict_opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ssl.create_default_context())
        )
        self.fallback_opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=_permissive_context())
        )
        self.mount_url = f"http://{host}:{self.server_address[1]}{PREFIX}"
        self.request_log = []
        self._thread = None

    def disable_strict_tls(self, exc: BaseException) -> None:
        with self._tls_lock:
            if not self.tls_strict:
                return
            self.tls_strict = False
        LOGGER.warning(
            "TLS verification for pub.fgislk.gov.ru is unavailable (%s); "
            "the bridge falls back to an unverified context",
            exc,
        )

    def start(self):
        self._thread = threading.Thread(
            target=self.serve_forever, name="fgislk-bridge", daemon=True
        )
        self._thread.start()
        return self

    def stop(self):
        try:
            self.shutdown()
        finally:
            self.server_close()

    @property
    def port(self) -> int:
        return self.server_address[1]

    def wms_url(self) -> str:
        return self.mount_url + "/wms"


def free_port(start: int = 8897, limit: int = 50) -> int:
    for port in range(start, start + limit):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("нет свободного порта для WMS-моста")
