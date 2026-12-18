<p align="center">
  <img alt="Logo" width="128" src="parser_2gis/data/images/icon.png"/>
</p>
<h1 align="center">Parser2GIS</h1>

**Parser2GIS** — парсер сайта [2GIS](https://2gis.ru/) с **нативным окном** (Tkinter) и CLI. Собирает организации в **CSV, XLSX и JSON**. По умолчанию в готовых сборках используется [Camoucat](https://github.com/daijro/camoucat) (бывший Camoufox) для обхода анти-бота; если он недоступен или не запустился — автоматически используется ваш браузер по умолчанию (Selenium).

![Скриншот](docs/screenshot.png)

## ℹ️ Описание

Парсер для автоматического сбора базы адресов и контактов предприятий, которые работают на территории России, Казахстана, Беларуси, Азербайджана, Киргизии, Узбекистана, Чехии, Египта, Италии, Саудовской Аравии, Кипра, ОАЭ, Чили, Катара, Омана, Бахрейна, Кувейта.

## ✨ Особенности

- 🖥️ Нативное GUI-приложение на Tkinter (без веб-сервера и вкладки браузера)
- ⌨️ CLI с такими же возможностями: `parser2gis -i ... -o ... -f ...`
- 📄 Три выходных формата: CSV, XLSX и JSON
- 🦊 Camoucat (Camoufox) по умолчанию в готовых сборках — отдельный профиль, не затрагивает вашу сессию Firefox; системный браузер (Selenium) — автоматический резерв
- 🚀 Автоматическая распаковка сжатого архива Camoucat при первом запуске
- ⚡ Параллельный запуск нескольких браузеров для разных ссылок
- 🛡️ Резервные варианты и подробный лог: если браузер не запустился/упал, парсер сообщит об этом и продолжит работу по возможности
- 🔗 Генератор ссылок по странам, городам и рубрикам с живым поиском, кнопками «Выделить все» / «Убрать все»
- ⚙️ Понятные настройки: у каждого параметра есть описание простым языком
- 🐧 `.deb`-пакет для Linux, готовые архивы для Linux/Windows/macOS (собираются в GitHub Actions)
- 💰 Бесплатный

## 📥 Установка

### Linux `.deb` (Debian, Ubuntu, Kali)

Скачать `parser2gis_2.0.0_amd64.deb` из [релизов](https://github.com/hindipython/2gisParser/releases/latest) и установить через `dpkg`:

```bash
sudo dpkg -i parser2gis_2.0.0_amd64.deb
# если не хватает зависимостей:
sudo apt-get install -f -y
parser2gis
```

Можно и через `apt`:

```bash
sudo apt install ./parser2gis_2.0.0_amd64.deb
```

После установки доступна команда `parser2gis` и ярлык **Parser2GIS** в меню приложений. Нативное окно GUI открывается сразу; при первом запуске парсинга сжатый Camoucat распакуется в `~/.cache/parser-2gis/camoufox`.

### Windows

1. Скачай `Parser2GIS-windows-x64.zip` из [релизов](https://github.com/hindipython/2gisParser/releases/latest).
2. Распакуй архив в любую папку (например, `C:\Parser2GIS`). Внутри:
   - `Parser2GIS.exe` — сама программа;
   - `_internal\` — библиотеки и Python;
   - `camoucat159-win-x64.tar.zst` — сжатый Camoucat (распакуется сам при первом парсинге).
3. Запусти `Parser2GIS.exe`. Если Windows покажет синее окно SmartScreen («Система Windows защитила ваш компьютер»), нажми **Подробнее → Всё равно запустить** (файл без цифровой подписи).
4. В окне программы вставь ссылки 2GIS (по одной на строку) или нажми **«Сгенерировать ссылки»**, укажи формат (CSV/XLSX/JSON) и путь файла, нажми **«Запуск»**.
5. При первом запуске Camoucat распакуется в `%LOCALAPPDATA%\parser-2gis\camoufox` (нужно ~1.5 ГБ свободного места) и будет использоваться автоматически.

CLI в Windows (PowerShell или cmd):

```powershell
.\Parser2GIS.exe -i "https://2gis.ru/moscow/search/Аптеки" -o result.csv -f csv --parser.max-records 100
```

Если Camoucat не запустится, программа напишет ошибку в лог и попробует системный браузер (Firefox/Chrome с `geckodriver`/`chromedriver` в `PATH`).

### macOS

1. Скачай `Parser2GIS-macos-arm64.tar.gz` (Apple Silicon) или `Parser2GIS-macos-x86_64.tar.gz` (Intel) из [релизов](https://github.com/hindipython/2gisParser/releases/latest).
2. Распакуй и перемести `Parser2GIS.app` в «Программы».
3. При первом запуске: правый клик по `Parser2GIS.app` → **Открыть** (если Gatekeeper блокирует неподписанное приложение).
4. GUI и Camoucat работают так же, как в Linux/Windows; архив Camoucat распакуется в `~/Library/Caches/parser-2gis/camoufox`.

### Linux архив (без установки)

`Parser2GIS-linux-x64.tar.zst` из релизов:

```bash
tar --zstd -xf Parser2GIS-linux-x64.tar.zst
./Parser2GIS-linux-x64/Parser2GIS
```

### Из исходников

Требуется Python 3.12+. GUI использует стандартный `tkinter` (в Windows/macOS он уже есть, в Linux — пакет `python3-tk`).

```bash
# GUI + CLI (базовые зависимости)
pip install -e .
# Для режима Camoucat (обход анти-бота) — пакет лаунчера и распаковщик .tar.zst
pip install -e ".[camoufox]"
# Драйвер браузера по умолчанию (пример для Debian/Ubuntu)
sudo apt install firefox-esr firefox-geckodriver  # или chromium chromium-driver
python parser-2gis.py
```

## ▶️ Запуск

```bash
# GUI (нативное окно)
parser2gis

# CLI
parser2gis -i "https://2gis.ru/moscow/search/Аптеки" -o result.csv -f csv --parser.max-records 100
```

Все аргументы CLI: `parser2gis --help`.

### Генератор ссылок

![Генератор ссылок](docs/screenshot_generator.png)

### Настройки

![Настройки](docs/screenshot_settings.png)

## 🦊 Режим Camoufox / Camoucat

[Camoucat](https://github.com/daijro/camoucat) (ранее Camoufox) — открытый анти-детект-браузер на базе Firefox. Используется отдельный профиль, ваша сессия Firefox не затрагивается. Релизы браузера: [github.com/daijro/camoucat/releases](https://github.com/daijro/camoucat/releases).

```bash
# если установлен .deb/архив — ничего настраивать не нужно, Camoucat уже внутри
# при установке из исходников:
pip install -e ".[camoufox]"

# вариант 1: архив camoucat-*-linux-x64.tar.zst лежит рядом с парсером —
# при первом запуске распакуется в ~/.cache/parser-2gis/camoufox автоматически
python parser-2gis.py

# вариант 2: указать бинарник вручную
python parser-2gis.py --chrome.binary_path ~/.cache/parser-2gis/camoufox/camoucat159-linux-x64/camoucat-bin
```

> **Где взять Camoufox:** в самом git-репозитории бинарник не хранится (распакованный ~2.5 ГБ). В готовых релизах (`.deb`, `.zip`, `.tar.gz`) сжатый архив `camoucat-*-*.tar.zst` уже лежит рядом с приложением и распаковывается автоматически. Если вы скачали только исходники: установите `pip install -e ".[camoufox]"`, затем скачайте и сожмите архив командой `python scripts/fetch_camoufox_archive.py` (или положите готовый `.tar.zst` в `dist_assets/`). Сборка в GitHub Actions делает это сама.

Если архив/бинарник Camoucat недоступен или браузер не запустился, парсер напишет ошибку в лог и автоматически переключится на системный браузер по умолчанию.

## 🔗 Использование вашей сессии Firefox

Если Firefox запущен с `--marionette`, парсер может подключиться к нему (порт `2828`) и работать в новой вкладке вашего браузера с вашими куками и авторизацией, не закрывая браузер и не удаляя куки.

```bash
firefox-esr --marionette
python parser-2gis.py
```

Без `--marionette` используется отдельный временный профиль.

## ⚡ Параллельный парсинг

В GUI: **Настройки → Парсер → Браузеров одновременно**. В CLI:

```bash
parser2gis -i "ссылка1" "ссылка2" "ссылка3" -o result.json -f json --parser.parallel-browsers 2
```

Каждый воркер запускает свой браузер и берёт ссылки из общей очереди. При падении браузера он перезапускается и ссылка повторяется один раз; все ошибки и пропущенные ссылки пишутся в лог.

## 🛠️ Сборка

```bash
pip install -e ".[dev,camoufox]"

# скачать официальный Camoucat, оставить только нужные ОС-шрифты и сжать в .tar.zst (~0.4–0.8 ГБ)
python scripts/fetch_camoufox_archive.py

# собрать приложение; архив Camoucat кладётся рядом с exe
python scripts/build_standalone.py

# Linux: собрать .deb
python scripts/build_deb.py
```

Результат: `dist/Parser2GIS/` (Windows/Linux) или `dist/Parser2GIS.app` (macOS), плюс `release/parser2gis_<версия>_<арх>.deb` для Linux. Кросс-платформенная сборка настроена в `.github/workflows/build.yml`.

## 🏛️ Архитектурные решения

См. [docs/adr](docs/adr).

## ❤️ Донат

USDT (TRC20):

```
TBtzcAiWroHQuvURrwjMXiRh4uG3Yfru7j
```

Bitcoin (BTC):

```
bc1qe0k47qldcerlry70xm88x7p4fjle2xxjt5tyef
```
