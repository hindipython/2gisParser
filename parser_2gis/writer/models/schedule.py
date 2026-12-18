"""Working schedule of a 2GIS catalog item.
Renders per-day hours into a single string."""
from __future__ import annotations

from pydantic import BaseModel, Field


class WorkingHour(BaseModel):
    # Значение в формате hh:mm
    from_: str = Field(..., alias='from')

    # Значение в формате hh:mm
    to: str


class ScheduleDay(BaseModel):
    # Часы работы
    working_hours: list[WorkingHour]


class Schedule(BaseModel):
    # Понедельник
    Mon: ScheduleDay | None = None

    # Вторник
    Tue: ScheduleDay | None = None

    # Среда
    Wed: ScheduleDay | None = None

    # Четверг
    Thu: ScheduleDay | None = None

    # Пятница
    Fri: ScheduleDay | None = None

    # Суббота
    Sat: ScheduleDay | None = None

    # Воскресенье
    Sun: ScheduleDay | None = None

    # Признак того, что организация работает круглосуточно 7 дней в неделю.
    # Если поле отсутствует, то организация не считается работающей круглосуточно.
    is_24x7: bool | None = None

    # Локализованное описание возможных изменений во времени работы.
    # Применяется для праздников, временных ограничений и т.д.
    description: str | None = None

    # Комментарий (например "Кругосуточно в праздничные дни")
    comment: str | None = None

    # Дата начала изменений в расписании работы. Формат: "YYYY-MM-DD"
    date_from: str | None = None

    # Дата конца изменений в расписании работы. Формат: "YYYY-MM-DD"
    date_to: str | None = None

    def to_str(self, join_char: str, add_comment: bool = False) -> str:
        """Schedule as a string.

        Args:
            join_char: Char for splitting split days.
            add_comment: Whether to add comment at the end.

        Returns:
            Schedule as a string.
        """
        days_mapping = dict(Mon='Пн', Tue='Вт', Wed='Ср', Thu='Чт', Fri='Пт', Sat='Сб', Sun='Вс')
        result = join_char.join(f'{ru}: ' + ', '.join(f'{h.from_}-{h.to}' for h in day.working_hours)
                                for en, ru in days_mapping.items() if (day := getattr(self, en)))
        if add_comment and self.comment:
            result += f' ({self.comment})'
        return result
