# -*- coding: utf-8 -*-
"""WFS-выборка ФГИС ЛК по охвату с адаптивным дроблением.

Портал ограничивает ручной полигон площадью 1 км². WFS-сервис такого
ограничения не имеет, поэтому плагин запрашивает охват напрямую и дробит
его только тогда, когда ответ упирается в лимит 1001 объекта.
"""

from __future__ import annotations

import base64
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import requests
import urllib3

from .catalog import Layer

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BBox = Tuple[float, float, float, float]
WFS_URL = "https://pub.fgislk.gov.ru/map/geo/map_api/geo"
AREA_URL = "https://pub.fgislk.gov.ru/map/geo/map_api/area"
ATTRS_URL = "https://pub.fgislk.gov.ru/map/geo/map_api/layer/attributesinfo"
DATA_CRS = "EPSG:4087"
FEATURE_LIMIT = 1001
SPLIT_THRESHOLD = 900
WORKERS = 4
ATTRIBUTE_WORKERS = 16
MAX_REQUESTS_PER_LAYER = 800
MAX_DEPTH = 10
MIN_TILE_SIZE = 20.0

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://pub.fgislk.gov.ru/map/",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Origin": "https://pub.fgislk.gov.ru",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Dest": "empty",
    "X-Requested-With": "XMLHttpRequest",
    "Cache-Control": "no-cache",
}


class WfsError(Exception):
    pass


def split_bbox(bbox: BBox) -> List[BBox]:
    xmin, ymin, xmax, ymax = bbox
    mid_x = (xmin + xmax) / 2.0
    mid_y = (ymin + ymax) / 2.0
    return [
        (xmin, ymin, mid_x, mid_y),
        (mid_x, ymin, xmax, mid_y),
        (xmin, mid_y, mid_x, ymax),
        (mid_x, mid_y, xmax, ymax),
    ]


def bbox_wkt(bbox: BBox) -> str:
    xmin, ymin, xmax, ymax = bbox
    return (
        f"SRID=3857;POLYGON(({xmin:.3f} {ymin:.3f},{xmax:.3f} {ymin:.3f},"
        f"{xmax:.3f} {ymax:.3f},{xmin:.3f} {ymax:.3f},"
        f"{xmin:.3f} {ymin:.3f}))"
    )


def feature_key(feature: dict) -> Tuple[str, str]:
    feature_id = feature.get("id")
    if feature_id is not None:
        return ("id", str(feature_id))
    payload = json.dumps(
        [feature.get("geometry"), feature.get("properties") or {}],
        sort_keys=True,
        ensure_ascii=False,
    )
    return ("hash", hashlib.sha256(payload.encode("utf-8")).hexdigest())


class WfsClient:
    """Потокобезопасный клиент WFS: у каждого потока своя Session."""

    def __init__(self, timeout: int = 90):
        self.timeout = timeout
        self._local = threading.local()

    def _session(self) -> requests.Session:
        session = getattr(self._local, "session", None)
        if session is None:
            session = requests.Session()
            session.headers.update(HEADERS)
            self._local.session = session
        return session

    def area_limit(self) -> Optional[float]:
        try:
            response = self._session().get(
                AREA_URL, timeout=20, verify=False
            )
            if response.status_code == 200:
                payload = response.json().get("payload") or {}
                value = payload.get("max-area")
                return float(value) if value is not None else None
        except (requests.RequestException, ValueError, TypeError):
            return None
        return None

    def attributes(self, layer_code: str, object_id: str
                   ) -> Optional[dict]:
        params = {"layer_code": layer_code, "object_id": object_id}
        try:
            response = self._session().get(
                ATTRS_URL, params=params, timeout=30, verify=False
            )
            if response.status_code == 200:
                payload = response.json().get("payload")
                return payload if isinstance(payload, dict) else None
        except (requests.RequestException, ValueError, TypeError):
            return None
        return None

    def fetch(self, layer: Layer, bbox: BBox, count: int = FEATURE_LIMIT
              ) -> Tuple[List[dict], int]:
        cql = f"INTERSECTS(spatial_geom, {bbox_wkt(bbox)})"
        encoded = base64.b64encode(cql.encode("ascii")).decode("ascii")
        params = {
            "version": "2.0.0",
            "OUTPUTFORMAT": "application/json",
            "REQUEST": "GetFeature",
            "TYPENAME": layer.name,
            "CQL_FILTER": encoded,
            "count": str(count),
            "selectControl": "true",
        }
        error = None
        for _attempt in range(2):
            try:
                response = self._session().get(
                    WFS_URL, params=params, timeout=self.timeout, verify=False
                )
                if response.status_code == 401:
                    raise WfsError(
                        "WFS вернул 401: нужен вход на портал или сессия"
                    )
                if response.status_code != 200:
                    snippet = response.text[:200].replace("\n", " ")
                    raise WfsError(
                        f"WFS HTTP {response.status_code}: {snippet}"
                    )
                data = response.json()
                features = data.get("features") or []
                matched = data.get("numberMatched")
                if matched is None:
                    matched = data.get("totalFeatures")
                if matched is None:
                    matched = len(features)
                return features, int(matched)
            except (requests.RequestException, ValueError, WfsError) as exc:
                error = exc
        raise WfsError(str(error) if error else "не удалось запросить WFS")


@dataclass
class TileResult:
    features: List[dict] = field(default_factory=list)
    requests: int = 0
    capped_tiles: int = 0
    incomplete: bool = False
    errors: List[str] = field(default_factory=list)

    def summary(self) -> str:
        parts = [f"{len(self.features)} объектов", f"{self.requests} запросов"]
        if self.capped_tiles:
            parts.append(f"{self.capped_tiles} плотных фрагментов")
        if self.incomplete:
            parts.append("охват сокращён")
        return ", ".join(parts)


def fetch_layer(
    client: WfsClient,
    layer: Layer,
    bbox: BBox,
    on_progress: Optional[Callable[[int, int, int], None]] = None,
) -> TileResult:
    """Скачивает слой фрагментами, дробит плотные фрагменты."""
    result = TileResult()
    queue: List[Tuple[BBox, int]] = [(tuple(bbox), 0)]
    seen: Dict[Tuple[str, str], dict] = {}

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        while queue:
            if result.requests >= MAX_REQUESTS_PER_LAYER:
                result.incomplete = True
                break
            wave = queue[:WORKERS]
            del queue[:WORKERS]
            futures = {
                pool.submit(client.fetch, layer, tile): (tile, depth)
                for tile, depth in wave
            }
            for future in as_completed(futures):
                tile, depth = futures[future]
                result.requests += 1
                try:
                    features, matched = future.result()
                except WfsError as exc:
                    message = str(exc)
                    if message not in result.errors:
                        result.errors.append(message)
                    continue
                for feature in features:
                    key = feature_key(feature)
                    if key not in seen:
                        seen[key] = feature

                capped = (
                    len(features) >= SPLIT_THRESHOLD
                    or matched > len(features)
                )
                xmin, ymin, xmax, ymax = tile
                can_split = (
                    depth < MAX_DEPTH
                    and (xmax - xmin) > MIN_TILE_SIZE
                    and (ymax - ymin) > MIN_TILE_SIZE
                )
                if capped:
                    result.capped_tiles += 1
                    if can_split:
                        queue.extend(
                            (part, depth + 1) for part in split_bbox(tile)
                        )
                    else:
                        result.incomplete = True

                if on_progress is not None:
                    on_progress(result.requests, len(queue), len(seen))

    result.features = list(seen.values())
    return result


def enrich_attributes(
    client: WfsClient,
    layer: Layer,
    features: List[dict],
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> int:
    """Догружает attributesinfo для объектов слоя.

    WFS отдаёт только id/label_name/externalid. Остальные поля карточки
    (включая ``tree_species``) доступны в
    ``layer/attributesinfo?layer_code=<code>&object_id=<id>``.
    Сервер не поддерживает пакетный запрос, поэтому на каждый объект
    уходит отдельный HTTP-запрос.
    """
    if not features:
        return 0
    layer_code = layer.name.split(":")[-1]

    targets = []
    for feature in features:
        feature_id = str(feature.get("id") or "")
        object_id = feature_id.rsplit(".", 1)[-1]
        if object_id.isdigit():
            targets.append((feature, object_id))
    if not targets:
        return 0

    enriched = 0
    with ThreadPoolExecutor(max_workers=ATTRIBUTE_WORKERS) as pool:
        futures = {
            pool.submit(client.attributes, layer_code, object_id): feature
            for feature, object_id in targets
        }
        for done, future in enumerate(as_completed(futures), start=1):
            feature = futures[future]
            try:
                payload = future.result()
            except Exception:  # noqa: BLE001
                payload = None
            if payload:
                properties = feature.setdefault("properties", {})
                for key, value in payload.items():
                    if value not in (None, ""):
                        properties[key] = value
                enriched += 1
            if on_progress is not None and (
                done == len(targets) or done % 25 == 0
            ):
                on_progress(done, len(targets))
    return enriched


# Совместимость со старым именем.
enrich_taxation = enrich_attributes
