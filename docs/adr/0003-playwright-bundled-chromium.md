# 0003. Playwright вместо pychrome, Chromium внутри exe

- Статус: заменено на [ADR 0006](0006-selenium-default-browser.md)
- Дата: 2026-12-16

## Контекст
Парсер управлял установленным Google Chrome через `pychrome` (CDP). Пользователю нужно было ставить Chrome отдельно. Обновления Chrome ломали совместимость. `pychrome` не развивается и синхронный.

## Решение
Использовать async API Playwright. Ядро парсинга экспортирует `run_parsing(urls, output_path, format, config, cancel)` из `parser_2gis.runner`: функция работает на asyncio, останавливается по `asyncio.Event` и закрывает браузер. Скрипт `scripts/build_standalone.py` скачивает Chromium с `PLAYWRIGHT_BROWSERS_PATH=0` в каталог пакета playwright и собирает PyInstaller onefile с `--collect-data playwright`.

## Последствия
- Exe не требует установленного Chrome.
- Версия Chromium зафиксирована версией Playwright.
- Размер exe растёт примерно на размер Chromium.
- При установке через pip Chromium ставится командой `python -m playwright install chromium`.
- Зависимость `pychrome` удаляется после завершения переноса.
