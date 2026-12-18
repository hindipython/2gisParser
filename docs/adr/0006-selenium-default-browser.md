# 0006. Selenium WebDriver и системный браузер по умолчанию

- Статус: принято
- Дата: 2026-12-16
- Заменяет: [ADR 0003](0003-playwright-bundled-chromium.md)

## Контекст
Playwright скачивает и хранит собственный Chromium, требует отдельной установки браузера (`python -m playwright install chromium`) и не использует установленный у пользователя браузер. Пользователь хочет, чтобы парсер работал через браузер по умолчанию.

## Решение
Заменить Playwright на `selenium>=4.24`.
- Браузер определяется через `xdg-settings get default-web-browser` (на Linux) с чтением `.desktop`-файла и fallback по `shutil.which`; `chrome.binary_path` по-прежнему переопределяет бинарник. Поддерживаются Firefox (geckodriver) и Chrome/Chromium (chromedriver).
- `Selenium Manager` в дистрибутиве может отсутствовать, поэтому явно передаётся `Service(executable_path=shutil.which(...))`; драйвер должен быть установлен в системе.
- Запускается временный профиль браузера (профиль пользователя не используется). `chrome.headless` и `chrome.disable_images` реализованы через опции/prefs браузера.
- Перехват ответов API каталога и блокировка запросов сделаны in-page JS-хуком на `XMLHttpRequest` и `fetch`; `parser_2gis/chrome/browser.py` предоставляет асинхронный адаптер страницы для существующего ядра парсеров.
- 404 определяется по `performance.getEntriesByType("navigation")[0].responseStatus`.
- GUI открывает NiceGUI в браузере по умолчанию (`webbrowser.open`).
- `scripts/build_standalone.py` больше не упаковывает Playwright/Chromium: браузер и WebDriver остаются системными.

## Последствия
- В рантайме и зависимостях нет Playwright и собственного Chromium.
- Размер exe существенно меньше: браузер не дублируется.
- Для работы нужны установленный браузер и соответствующий WebDriver в `PATH`.
- Referer при навигации не выставляется (Selenium не поддерживает его без расширения/прокси).
- Опциональный режим Camoufox: при `chrome.binary_path`, указывающем на camoufox/camoucat, используется его Playwright-лаунчер (fingerprint-конфиг нужен для обхода анти-бота 2GIS); по умолчанию Selenium/системный браузер.
- Если Firefox запущен с `--marionette`, парсер подключается к нему через geckodriver `--connect-existing` (порт 2828) и работает в отдельной новой вкладке: куки пользователя не удаляются, вкладки не закрываются, после завершения браузер остаётся открытым. Без Marionette запускается отдельный временный профиль.
- В Firefox индикатор удалённого управления (робот и красная полоса) скрыт через `userChrome.css` временного профиля; `navigator.webdriver` в современном Firefox отключить нельзя. В Chrome отключены `enable-automation`/`AutomationControlled` и подменён `navigator.webdriver`.
