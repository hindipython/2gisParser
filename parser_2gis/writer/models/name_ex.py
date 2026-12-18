"""Extended name of a 2GIS catalog item.
Primary name, extension and legal name."""
from __future__ import annotations

from pydantic import BaseModel


class NameEx(BaseModel):
    # Собственное имя филиала
    primary: str

    # Расширение имени филиала (например "кафе")
    extension: str | None = None

    # Юридическое название филиала (например "ООО Солнышко")
    legal_name: str | None = None

    # Описание филиала (например "Склад")
    description: str | None = None

    # Короткое имя на карте
    short_name: str | None = None

    # Дополнительная информация к названию филиала,
    # которая должна быть показана в развёрнутой карточке
    addition: str | None = None
