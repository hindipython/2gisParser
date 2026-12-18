"""Review summary of a 2GIS catalog item.
Rating and review count."""
from __future__ import annotations

from pydantic import BaseModel


class Reviews(BaseModel):
    # Общий рейтинг
    general_rating: float | None = None

    # Общее кол-во отзывов
    general_review_count: int | None = None
