"""Rubric (category) of a 2GIS catalog item.
Primary or additional business category."""
from __future__ import annotations

from pydantic import BaseModel


class Rubric(BaseModel):
    # Уникальный идентификатор рубрики
    id: str

    # Тип рубрики.
    # Возможные значения:
    # * `primary` — основная
    # * `additional` — дополнительная
    kind: str

    # Собственное имя рубрики
    name: str

    # Короткий идентификатор рубрики
    short_id: int

    # Транслированное название страницы в web
    alias: str | None = None

    # Идентификатор объединяющей рубрики
    parent_id: str | None = None
