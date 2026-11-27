# -*- coding: utf-8 -*-
"""Каталог лесных слоёв публичной карты ФГИС ЛК.

55 слоёв в 4 разделах. Слои NSPD и картооснова OSM намеренно
не включены; из картооснов оставлены только две ЕЭКО.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class Layer:
    """Лесной слой GeoServer ФГИС ЛК."""

    name: str
    title: str
    geom: str = "Unknown"
    style: str = ""
    label_style: str = ""
    max_scale: Optional[int] = None

    @property
    def has_labels(self) -> bool:
        return bool(self.label_style)


GROUPS: List[Tuple[str, List[Layer]]] = [
    ('Базовые слои', [
        Layer('FOREST_LAYERS:FORESTRY', 'Границы лесничеств', 'POLYGON', 'FOREST_LAYERS:FORESTRY', 'FOREST_LAYERS:label-FORESTRY', 5000000),
        Layer('FOREST_LAYERS:DISTRICT_FORESTRY', 'Границы участковых лесничеств', 'POLYGON', 'FOREST_LAYERS:DISTRICT_FORESTRY', 'FOREST_LAYERS:label-DISTRICT_FORESTRY', 1000000),
        Layer('FOREST_LAYERS:QUARTER', 'Лесные кварталы', 'POLYGON', 'FOREST_LAYERS:QUARTER', 'FOREST_LAYERS:label-QUARTER', 100000),
        Layer('FOREST_LAYERS:TAXATION_PIECE', 'Лесотаксационные выделы', 'POLYGON', 'FOREST_LAYERS:TAXATION_PIECE', 'FOREST_LAYERS:label-TAXATION_PIECE', 50000),
        Layer('FOREST_LAYERS:FOREST_STEAD', 'Лесные участки', 'POLYGON', 'FOREST_LAYERS:FOREST_STEAD', '', 500000),
        Layer('FOREST_LAYERS:PART_FOREST_STEAD', 'Части лесных участков', 'POLYGON', 'FOREST_LAYERS:PART_FOREST_STEAD', '', 200000),
        Layer('FOREST_LAYERS:CLEARCUT', 'Лесосека', 'POLYGON', 'FOREST_LAYERS:CLEARCUT', '', 100000),
        Layer('FOREST_LAYERS:FIRES', 'Пожары', 'POINT', 'FOREST_LAYERS:FIRES', '', None),
        Layer('FOREST_LAYERS:CLEARCUT_ARCHIVE', 'Архивные лесосеки', 'POLYGON', 'FOREST_LAYERS:CLEARCUT_ARCHIVE', '', 100000),
        Layer('FOREST_LAYERS:NOT_OPERATIONAL_SQUARE_CLEARCUT_BIODIVERSITY_OBJECTS', 'Неэксплуатационные площади лесосеки и объекты биоразнообразия', 'POLYGON', 'FOREST_LAYERS:NOT_OPERATIONAL_SQUARE_CLEARCUT_BIODIVERSITY_OBJECTS', '', 100000),
        Layer('FOREST_LAYERS:ACTUAL_FOREST_ROAD', 'Созданная лесная дорога', 'LINE', 'FOREST_LAYERS:ACTUAL_FOREST_ROAD', '', 200000),
        Layer('FOREST_LAYERS:SCHEDULED_FOREST_ROAD', 'Планируемые к созданию лесные дороги', 'LINE', 'FOREST_LAYERS:SCHEDULED_FOREST_ROAD', '', 200000),
        Layer('FOREST_LAYERS:PARK_AREA', 'Лесопарковые зоны', 'POLYGON', 'FOREST_LAYERS:PARK_AREA', '', 50000),
        Layer('FOREST_LAYERS:GREEN_AREA', 'Зеленые зоны', 'POLYGON', 'FOREST_LAYERS:GREEN_AREA', '', 50000),
        Layer('FOREST_LAYERS:SPECIAL_CONDITION_AREA', 'Зоны с особыми условиями использования территорий', 'POLYGON', 'FOREST_LAYERS:SPECIAL_CONDITION_AREA', '', 100000),
        Layer('FOREST_LAYERS:SPECIAL_PROTECT_STEAD', 'Особо защитные участки лесов', 'POLYGON', 'FOREST_LAYERS:SPECIAL_PROTECT_STEAD', '', 50000),
        Layer('FOREST_LAYERS:FOREST_PURPOSE', 'Виды лесов в соответствии с их целевым назначением', 'POLYGON', 'FOREST_LAYERS:FOREST_PURPOSE', '', 50000),
        Layer('FOREST_LAYERS:PROTECTIVE_FOREST', 'Категории защитных лесов', 'POLYGON', 'FOREST_LAYERS:PROTECTIVE_FOREST', '', 50000),
        Layer('FOREST_LAYERS:PROTECTIVE_FOREST_SUBCATEGORY', 'Запись о ценных лесах и лесах, выполняющих функции защиты природных и иных объектов', 'POLYGON', 'FOREST_LAYERS:PROTECTIVE_FOREST_SUBCATEGORY', '', 50000),
        Layer('FOREST_LAYERS:TIMBER_YARD', 'Пункты складирования древесины', 'POINT', 'FOREST_LAYERS:TIMBER_YARD', '', 500000),
        Layer('FOREST_LAYERS:PROCESSING_OBJECT', 'Объекты лесоперерабатывающей инфраструктуры', 'POINT', 'FOREST_LAYERS:PROCESSING_OBJECT', '', 500000),
        Layer('FOREST_LAYERS:OTHER_OBJECT', 'Объекты, не связанные с созданием лесной инфраструктуры (ОКС)', 'POINT', 'FOREST_LAYERS:OTHER_OBJECT', '', 500000),
        Layer('FOREST_LAYERS:FORESTRY_BOUNDARY', 'Границы МО (сведения о составе и границах земель лесного фонда, составе земель иных категорий, на которых расположены леса на территории МО)', 'POLYGON', 'FOREST_LAYERS:FORESTRY_BOUNDARY', '', 500000),
    ]),
    ('Общедоступные сведения', [
        Layer('FOREST_LAYERS:COMMON_ABOUT_ZLF', 'Общедоступные сведения о границах земель лесного фонда и земель иных категорий, на которых расположены леса', 'POLYGON', 'FOREST_LAYERS:COMMON_ABOUT_ZLF', 'FOREST_LAYERS:label-COMMON_ABOUT_ZLF', 1000000),
        Layer('FOREST_LAYERS:MANAGEMENT_OBJECT', 'Границы объектов лесоустройства с указанием планируемого года проведения мероприятий по лесоустройству в соответствии с федеральным планом проведения лесоустройства', 'POLYGON', 'FOREST_LAYERS:MANAGEMENT_OBJECT', 'FOREST_LAYERS:label-MANAGEMENT_OBJECT', 1000000),
        Layer('FOREST_LAYERS:INFO_MONITORING_GIL', 'Информация о результатах дистанционного мониторинга использования лесов, проведенного в рамках государственной инвентаризации лесов', 'POLYGON', 'FOREST_LAYERS:INFO_MONITORING_GIL', 'FOREST_LAYERS:label-INFO_MONITORING_GIL', 1000000),
        Layer('FOREST_LAYERS:FOREST_CHARACTERISTIC', 'Общедоступная информация о показателях государственной инвентаризации лесов в части обобщенных данных о количественных и качественных характеристиках лесов', 'POLYGON', 'FOREST_LAYERS:FOREST_CHARACTERISTIC', 'FOREST_LAYERS:label-FOREST_CHARACTERISTIC', 1000000),
        Layer('FOREST_LAYERS:PROTECTION_DISTRICT', 'Сведения о лесозащитном районировании', 'POLYGON', 'FOREST_LAYERS:PROTECTION_DISTRICT', 'FOREST_LAYERS:label-PROTECTION_DISTRICT', 1000000),
        Layer('FOREST_LAYERS:FOREST_DISTRICT', 'Границы лесных районов', 'POLYGON', 'FOREST_LAYERS:FOREST_DISTRICT', 'FOREST_LAYERS:label-FOREST_DISTRICT', 1000000),
        Layer('FOREST_LAYERS:FOREST_ZONE', 'Границы лесорастительных зон', 'POLYGON', 'FOREST_LAYERS:FOREST_ZONE', 'FOREST_LAYERS:label-FOREST_ZONE', 1000000),
        Layer('FOREST_LAYERS:FOREST_SEED_PLANTATION', 'Границы лесосеменных районов основных лесообразующих пород', 'POLYGON', 'FOREST_LAYERS:FOREST_SEED_PLANTATION', 'FOREST_LAYERS:label-FOREST_SEED_PLANTATION', 1000000),
        Layer('FOREST_LAYERS:RECORD_COMPOSITION_GLR', 'Записи о составе и границах земель лесного фонда и земель иных категорий, на которых расположены леса на территории субъекта РФ', 'POLYGON', 'FOREST_LAYERS:RECORD_COMPOSITION_GLR', 'FOREST_LAYERS:label-RECORD_COMPOSITION_GLR', 1000000),
        Layer('FOREST_LAYERS:DIGITAL_BASIS_GIL', 'Актуализированная цифровая основа, полученная в рамках государственной инвентаризации лесов', 'POLYGON', 'FOREST_LAYERS:DIGITAL_BASIS_GIL', 'FOREST_LAYERS:label-DIGITAL_BASIS_GIL', 1000000),
        Layer('FOREST_LAYERS:LIMITATION_STAY_FOREST', 'Участки на картах, на которых действует ограничение пребывания граждан в лесу (с причиной указания и отображением документа, обосновывающего ограничение)', 'POLYGON', 'FOREST_LAYERS:LIMITATION_STAY_FOREST', 'FOREST_LAYERS:label-LIMITATION_STAY_FOREST', 1000000),
    ]),
    ('Лесоустройство', [
        Layer('FOREST_LAYERS:FORESTRY_MANAGEMENT', 'Границы лесничеств (Лесоустройство)', 'POLYGON', 'FOREST_LAYERS:FORESTRY_MANAGEMENT', '', 5000000),
        Layer('FOREST_LAYERS:DISTRICT_FORESTRY_MANAGEMENT', 'Границы участковых лесничеств (Лесоустройство)', 'POLYGON', 'FOREST_LAYERS:DISTRICT_FORESTRY_MANAGEMENT', '', 1000000),
        Layer('FOREST_LAYERS:QUARTER_MANAGEMENT', 'Лесные кварталы (Лесоустройство)', 'POLYGON', 'FOREST_LAYERS:QUARTER_MANAGEMENT', '', 100000),
        Layer('FOREST_LAYERS:TAXATION_PIECE_MANAGEMENT', 'Лесотаксационные выделы (Лесоустройство)', 'POLYGON', 'FOREST_LAYERS:TAXATION_PIECE_MANAGEMENT', '', 50000),
        Layer('FOREST_LAYERS:OZUL_MANAGEMENT', 'Особо защитные участки лесов (Лесоустройство)', 'POLYGON', 'FOREST_LAYERS:OZUL_MANAGEMENT', '', 500000),
        Layer('FOREST_LAYERS:VLSCN_MANAGEMENT', 'Виды лесов в соответствии с их целевым назначением (Лесоустройство)', 'POLYGON', 'FOREST_LAYERS:VLSCN_MANAGEMENT', '', 500000),
        Layer('FOREST_LAYERS:KZL_MANAGEMENT', 'Категории защитных лесов (Лесоустройство)', 'POLYGON', 'FOREST_LAYERS:KZL_MANAGEMENT', '', 500000),
        Layer('FOREST_LAYERS:PROTECTIVE_FOREST_SUBCATEGORY_MANAGEMENT', 'Запись о ценных лесах и лесах, выполняющих функции защиты природных и иных объектов (Лесоустройство)', 'POLYGON', 'FOREST_LAYERS:PROTECTIVE_FOREST_SUBCATEGORY_MANAGEMENT', '', 500000),
    ]),
    ('Тематические карты', [
        Layer('FOREST_LAYERS:FORESTRY_TAXATION_DATE', 'Информация о давности проведения лесоустройства в отношении лесничеств', 'POLYGON', 'FOREST_LAYERS:FORESTRY_TAXATION_DATE', '', 5000000),
        Layer('FOREST_LAYERS:DISTRICT_FORESTRY_TAXATION_DATE', 'Информация о давности проведения лесоустройства в отношении участковых лесничеств', 'POLYGON', 'FOREST_LAYERS:DISTRICT_FORESTRY_TAXATION_DATE', '', 1000000),
        Layer('FOREST_LAYERS:FOREST_CHANGE', 'Лесоизменения', 'POLYGON', 'FOREST_LAYERS:FOREST_CHANGE', '', 50000),
        Layer('FOREST_LAYERS:QUARTER_FIRE_DANGER', 'Классы природной пожарной опасности лесов', 'POLYGON', 'FOREST_LAYERS:QUARTER_FIRE_DANGER', '', 100000),
        Layer('FOREST_LAYERS:TAXATION_PIECE_PVS', 'Преобладающие породы и группы возраста', 'POLYGON', 'FOREST_LAYERS:TAXATION_PIECE_PVS', '', 50000),
        Layer('FOREST_LAYERS:TAXATION_PIECE_BONITET', 'Классы бонитета', 'POLYGON', 'FOREST_LAYERS:TAXATION_PIECE_BONITET', '', 50000),
        Layer('FOREST_LAYERS:PHOTOFIXATION_DATE_TAXATION_PIECE', 'Материалы фотофиксации лесотаксационного выдела', 'POLYGON', 'FOREST_LAYERS:PHOTOFIXATION_DATE_TAXATION_PIECE', '', 50000),
        Layer('FOREST_LAYERS:TAXATION_PIECE_TIMBER_STOCK', 'Запас древесины, куб.м/га', 'POLYGON', 'FOREST_LAYERS:TAXATION_PIECE_TIMBER_STOCK', '', 50000),
        Layer('FOREST_LAYERS:PHOTOFIXATION_DATE_FOREST_STEAD', 'Материалы фотофиксации лесного участка', 'POLYGON', 'FOREST_LAYERS:PHOTOFIXATION_DATE_FOREST_STEAD', '', 50000),
        Layer('FOREST_LAYERS:TAXATION_PIECE_EVENT_SCORE', 'Информация о результатах оценки лесохозяйственных мероприятий', 'POLYGON', 'FOREST_LAYERS:TAXATION_PIECE_EVENT_SCORE', '', 50000),
        Layer('FOREST_LAYERS:PHOTOFIXATION_DATE_CLEARCUT', 'Материалы фотофиксации лесосеки', 'POLYGON', 'FOREST_LAYERS:PHOTOFIXATION_DATE_CLEARCUT', '', 100000),
        Layer('FOREST_LAYERS:TAXATION_PIECE_EVENT_TYPE', 'Границы лесных участков, на которых проведены мероприятия по сохранению лесов', 'POLYGON', 'FOREST_LAYERS:TAXATION_PIECE_EVENT_TYPE', '', 50000),
        Layer('FOREST_LAYERS:EVENT_CONSERVATION_FOREST', 'Мероприятия по сохранению лесов', 'POINT', 'FOREST_LAYERS:EVENT_CONSERVATION_FOREST', '', 1000000),
    ]),
]

LAYERS: List[Layer] = [layer for _title, items in GROUPS for layer in items]
LAYER_BY_NAME = {layer.name: layer for layer in LAYERS}
LAYER_COUNT = len(LAYERS)


@dataclass(frozen=True)
class Basemap:
    """Картографическая основа ЕЭКО."""

    key: str
    title: str
    max_zoom: int = 18


BASEMAPS: List[Basemap] = [
    Basemap("eeko-orto", "ЕЭКО. Ортофотопланы", 18),
    Basemap("eeko-topo", "ЕЭКО. Цифровая топографическая карта", 16),
]
