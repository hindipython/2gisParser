# История изменений

## [Невошедшее]

## [2.0.0] - не выпущено
### Изменено
- Минимальная версия Python 3.12. Конфигурация перенесена в `pyproject.toml`, `setup.py`, `setup.cfg`, `tox.ini` удалены ([ADR 0001](docs/adr/0001-python-312-pyproject.md)).
- Переход на pydantic v2, настройки проверяются при присваивании ([ADR 0002](docs/adr/0002-pydantic-v2.md)).
- Браузер: Selenium WebDriver и системный браузер по умолчанию (Firefox/Chrome/Chromium) вместо Playwright и встроенного Chromium ([ADR 0003](docs/adr/0003-playwright-bundled-chromium.md), [ADR 0006](docs/adr/0006-selenium-default-browser.md)).
- Режим Camoufox/Camoucat: опциональный анти-детект-браузер; сжатый .tar.zst архив распаковывается в кэш при первом запуске (`scripts/fetch_camoufox_archive.py` + `scripts/build_standalone.py`).
- GUI: NiceGUI вместо PySimpleGUI ([ADR 0004](docs/adr/0004-nicegui.md)).
- Новый порядок колонок CSV/XLSX: наименование, телефоны, адрес, город, рубрики, часы работы, рейтинг, отзывы, контакты, затем справочные данные ([ADR 0005](docs/adr/0005-csv-column-order.md)).

### Добавлено
- Скрипт сборки exe `scripts/build_standalone.py` (PyInstaller `--onedir`; браузер и WebDriver в сборку не входят).

## [1.2.1] - 14-03-2024
### Добавлено
- Добавлена поддержка парсинга остановок. Fix [issue](https://github.com/hindipython/2gisParser/issues/52).
- Генератор ссылок добавляет в URL сортировку по алфавиту для исключения повторений поисковой выдачи при навигации по страницам.
- Обновлён список рубрик.

## [1.2.0] - 08-02-2024
### Добавлено
- Небольшой багфикс схемы ответов сервера.
- Поддержка ссылок организаций `https://2gis.ru/<city>/firm/<firm_id>`.
- Обновлён список рубрик и городов.

## [1.1.2] - 08-03-2023
### Добавлено
- Поддержка Chrome v111.
- Новый город Басра (Ирак).
- Обновлён список рубрик и городов.

## [1.1.1] - 03-02-2023
### Добавлено
- Обновлён список рубрик и городов.
- Добавлены поля контактов "Telegram", "Viber" и "WhatsApp".

## [1.1.0] - 05-01-2023
### Добавлено
- Обновлён список рубрик и городов.
- Добавлены поля "Рейтинг" и "Количество отзывов".
- Добавлена возможность записи результата в Excel таблицу.
- Добавлена автоматическая навигация к странице, если в URL есть параметр страницы `/page/<номер_страницы>`.

## [0.1.10] - 25-10-2022
### Добавлено
- Обновлён список рубрик и городов.

### Исправлено
- Отключен скрытый режим парсинга по-умолчанию.

## [0.1.9] - 18-08-2022
### Добавлено
- Новые рубрики: *Клубы настольного тенниса, Атрибутика для болельщиков, Полицейские станции*.
- Поддержка парсинга ссылок "В здании". Fix [issue](https://github.com/hindipython/2gisParser/issues/13), см. [wiki](https://github.com/hindipython/2gisParser/wiki/URLs).

## [0.1.8] - 10-08-2022
### Добавлено
- Совместимость с Windows 7, Windows 8.

## [0.1.7] - 19-07-2022
### Исправлено
- Возможная [ошибка](https://github.com/hindipython/2gisParser/issues/9) во время получения новго ключа авторизации.
- [Баг](https://github.com/hindipython/2gisParser/issues/7) связаный с остановкой парсера и не переходу к следующей ссылке при возникновении ошибки.

### Добавлено
- Новые рубрики: *Прокат компьютеров / ноутбуков, Буккроссинг, Пляжные принадлежности, Администрация города / посёлка / села*.

## [0.1.6] - 03-07-2022
### Исправлено
- Исправлен релиз под Linux.
- Пропуск [некорректных ответов](https://github.com/hindipython/2gisParser/issues/4#issuecomment-1172172691) сервера (JSON expected).

### Добавлено
- Новые страны: *Кувейт*.
- Новые рубрики: *Купальники, Мебель для салонов красоты, Дневные детские лагеря*.

## [0.1.5] - 25-05-2022
### Испрвлено
- Исправлен баг с редкой ошибкой чтения ответа сервера при парсинге CSV.

### Добавлено
- Колонка "Часовой пояс" в CSV.

## [0.1.4] - 24-05-2022
### Испрвлено
- Исправлен баг с неполным удалением временного профиля браузера.

## [0.1.3] - 23-05-2022
### Испрвлено
- CSV: Исправлено название колонки `Веб сайт` -> `Веб-сайт`.
- Usage: Убрана ошибочно влезшая версия конфигурации.

## [0.1.2] - 22-05-2022
### Добавлено
- Предупреждение при неудачной попытке загрузки GUI.

## [0.1.1] - 22-05-2022
### Исправлено
- Ссылка на репозиторий внутри модуля и в манифесте.

## [0.1.0] - 22-05-2022
### Добавлено
- Первый релиз.


[Невошедшее]: https://github.com/hindipython/2gisParser/compare/v1.2.1...HEAD
[1.2.1]: https://github.com/hindipython/2gisParser/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/hindipython/2gisParser/compare/v1.1.2...v1.2.0
[1.1.2]: https://github.com/hindipython/2gisParser/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/hindipython/2gisParser/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/hindipython/2gisParser/compare/v0.1.10...v1.1.0
[0.1.10]: https://github.com/hindipython/2gisParser/compare/v0.1.9...v0.1.10
[0.1.9]: https://github.com/hindipython/2gisParser/compare/v0.1.8...v0.1.9
[0.1.8]: https://github.com/hindipython/2gisParser/compare/v0.1.7...v0.1.8
[0.1.7]: https://github.com/hindipython/2gisParser/compare/v0.1.6...v0.1.7
[0.1.6]: https://github.com/hindipython/2gisParser/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/hindipython/2gisParser/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/hindipython/2gisParser/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/hindipython/2gisParser/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/hindipython/2gisParser/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/hindipython/2gisParser/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/hindipython/2gisParser/releases/tag/v0.1.0
