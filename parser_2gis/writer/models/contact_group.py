"""Contact groups of a 2GIS catalog item.
Phones, e-mails, sites and social links."""
from __future__ import annotations

from pydantic import BaseModel

from .schedule import Schedule


class Contact(BaseModel):
    # Тип контакта.
    # Возможные значения:
    # * `email` — электронная почта
    # * `website` — сайт, протокол http
    # * `phone` — телефон
    # * `fax` — факс
    # * `icq` — аккаунт в ICQ
    # * `jabber` — Jabber
    # * `skype` — Skype
    # * `vkontakte` — ВКонтакте
    # * `twitter` — Twitter
    # * `instagram` — Instagram
    # * `facebook` — Facebook
    # * `pobox` — P.O.Box (абонентский ящик)
    # * `youtube` — Youtube
    # * `odnoklassniki` — ok.ru
    # * `googleplus` — Google +
    # * `linkedin` — Linkedin
    # * `pinterest` — Pinterest
    # * `whatsapp` — Whatsapp
    # * `telegram` — Telegram
    # * `viber` — Viber
    type: str

    # Техническое значение контакта (например "Телефон в международном формате")
    value: str

    # Значение контакта для вывода на экран (например "e-mail Иванова")
    text: str | None = None

    # Ссылка на сайт или социальную сеть
    url: str | None = None

    # Значение контакта для вывода на принтер (например "e-mail Иванова")
    print_text: str | None = None

    # Уточняющая информация о контакте (например "для деловой переписки")
    comment: str | None = None


class ContactGroup(BaseModel):
    # Список контактов
    contacts: list[Contact]

    # Расписание группы контактов
    schedule: Schedule | None = None

    # Комментарий к группе контактов (например "Многокональный телефон")
    comment: str | None = None

    # Имя группы контактов (например "Сервисный центр")
    name: str | None = None
