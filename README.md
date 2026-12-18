<p align="center">
  <a href="#-описание">
    <img alt="Logo" width="128" src="https://user-images.githubusercontent.com/20641837/174094285-6e32eb04-7feb-4a60-bddf-5a0fde5dba4d.png"/>
  </a>
</p>
<h1 align="center">Parser2GIS</h1>

<p align="center">
  <a href="https://github.com/hindipython/2gisParser/actions/workflows/tests.yml"><img src="https://github.com/hindipython/2gisParser/actions/workflows/tests.yml/badge.svg" alt="Tests"/></a>
  <a href="https://github.com/hindipython/2gisParser/releases"><img src="https://img.shields.io/github/downloads/hindipython/2gisParser/total.svg" alt="Downloads"/></a>
</p>

**Parser2GIS** — парсер сайта [2GIS](https://2gis.ru/) с **нативным окном** (Tkinter) и CLI. Собирает организации в **CSV, XLSX и JSON**, работает через ваш браузер по умолчанию (Selenium) или через [Camoucat](https://github.com/daijro/camoucat) (бывший Camoufox) для обхода анти-бота.

![Скриншот](docs/screenshot.png)

## ℹ️ Описание

Парсер для автоматического сбора базы адресов и контактов предприятий, которые работают на территории России, Казахстана, Беларуси, Азербайджана, Киргизии, Узбекистана, Чехии, Египта, Италии, Саудовской Аравии, Кипра, ОАЭ, Чили, Катара, Омана, Бахрейна, Кувейта.

## ✨ Особенности

- 🖥️ Нативное GUI-приложение на Tkinter (без веб-сервера и вкладки браузера)
- ⌨️ CLI с такими же возможностями: `parser2gis -i ... -o ... -f ...`
- 📄 Три выходных формата: CSV, XLSX и JSON
- 🦊 Режим Camoucat (Camoufox) для обхода анти-бота 2GIS — отдельный профиль, не затрагивает вашу сессию Firefox
- 🚀 Автоматическая распаковка сжатого архива Camoucat при первом запуске
- ⚡ Параллельный запуск нескольких браузеров для разных ссылок
- 🛡️ Резервные варианты и подробный лог: если браузер не запустился/упал, парсер сообщит об этом и продолжит работу по возможности
- 🔗 Генератор ссылок по странам, городам и рубрикам с живым поиском, кнопками «Выделить все» / «Убрать все»
- ⚙️ Понятные настройки: у каждого параметра есть описание простым языком
- 🐧 `.deb`-пакет для Linux, готовые архивы для Linux/Windows/macOS (собираются в GitHub Actions)
- 💰 Бесплатный

## 📥 Установка

### Linux `.deb` (Debian, Ubuntu, Kali)

```bash
sudo apt install ./parser2gis_2.0.0_amd64.deb
parser2gis
```

Если `apt` пишет предупреждение про пользователя `_apt` и `/home/...`, скопируйте файл в `/tmp`:

```bash
cp parser2gis_2.0.0_amd64.deb /tmp/
sudo apt install /tmp/parser2gis_2.0.0_amd64.deb
```

После установки доступна команда `parser2gis` и ярлык **Parser2GIS** в меню приложений. Нативное окно GUI открывается сразу; при первом запуске парсинга сжатый Camoucat распакуется в `~/.cache/parser-2gis/camoufox`.

### Готовый архив

Скачайте [последний релиз](https://github.com/hindipython/2gisParser/releases/latest):

- Linux: `Parser2GIS-*.tar.zst` → распаковать и запустить `Parser2GIS`;
- Windows: `Parser2GIS-*.zip` → распаковать и запустить `Parser2GIS.exe`;
- macOS: `Parser2GIS-*.tar.gz` (`Parser2GIS.app`).

Сжатый архив Camoucat уже лежит рядом с приложением и распаковывается автоматически при первом парсинге.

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
