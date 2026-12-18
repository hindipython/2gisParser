"""Organization that owns a 2GIS catalog item.
Id, name and branch count."""
from __future__ import annotations

from pydantic import BaseModel


class Org(BaseModel):
    # Идентификатор
    id: str

    # Собственное имя организации
    name: str

    # Количество филиалов данной организации
    branch_count: int
