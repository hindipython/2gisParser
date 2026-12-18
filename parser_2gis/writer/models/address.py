"""Address part of a 2GIS catalog item.
Postal and building identifiers."""
from __future__ import annotations

from pydantic import BaseModel


class Address(BaseModel):
    # Уникальный идентификатор дома, к которому относится данный адрес
    building_id: str | None = None

    # Название здания (в адресе для филиалов)
    building_name: str | None = None

    # Уникальный почтовый код здания
    building_code: str | None = None

    # Почтовый индекс
    postcode: str | None = None

    # Makani адрес объекта
    makani: str | None = None
