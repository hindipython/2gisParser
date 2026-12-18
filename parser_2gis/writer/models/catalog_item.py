"""Root model of a 2GIS catalog item (firm, building, street, etc.).
Also derives the 2GIS URL and UTC offset string."""
from __future__ import annotations

from pydantic import BaseModel, field_validator

from .address import Address
from .adm_div_item import AdmDivItem
from .contact_group import ContactGroup
from .name_ex import NameEx
from .org import Org
from .point import Point
from .reviews import Reviews
from .rubric import Rubric
from .schedule import Schedule


class CatalogItem(BaseModel):
    # Уникальный идентификатор филиала организации (например "141265769336625_f91d4H3777058262347790J0e8g28765")
    id: str

    # Адрес объекта
    address: Address | None = None

    # Уточнение о местоположении филиала по указанному адресу (например "офис 413")
    address_comment: str | None = None

    # Представление поля address в виде одной строки (например "Димитрова проспект, 7")
    address_name: str | None = None

    # Принадлежность к административной территории
    adm_div: list[AdmDivItem] = []

    # Алиас города, в котором находится объект (например "perm")
    city_alias: str | None = None

    # Контакты филиала
    contact_groups: list[ContactGroup] = []

    # Текущая локаль для региона (например "ru_RU")
    locale: str

    # Полное собственное название филиала или название организации (например "Солнышко, кафе")
    name: str | None = None

    # Расширеное название филиала
    name_ex: NameEx | None = None

    # Отзывы
    reviews: Reviews | None = None

    # Организация
    org: Org | None = None

    # Координаты точки поиска, заданные в системе координат WGS84 в формате lon, lat
    point: Point | None = None

    # Уникальный идентификатор проекта
    region_id: str | None = None

    # Уникальный идентификатор сегмента
    segment_id: str | None = None

    # Рубрики филиала
    rubrics: list[Rubric] = []

    # Время работы
    schedule: Schedule | None = None

    # Смещение таймзоны в минутах относительно UTC0 (например "420")
    timezone_offset: int | None = None

    # Тип объекта
    type: str

    # Признак удаленного объекта
    is_deleted: bool | None = None

    @field_validator('adm_div', 'contact_groups', 'rubrics', mode='before')
    @classmethod
    def null_to_empty(cls, v: object) -> object:
        """API sends null for an empty list: keep the firm instead of dropping it."""
        return [] if v is None else v

    @property
    def url(self) -> str:
        return f'https://2gis.com/firm/{self.id.split("_")[0]}'

    @property
    def timezone(self) -> str | None:
        if self.timezone_offset is None:
            return None
        sign = '-' if self.timezone_offset < 0 else '+'
        h, m = divmod(abs(self.timezone_offset), 60)
        return f'{sign}{h:02d}:{m:02d}'
