# CLAUDE.md

Этот файльчик дает основные указания для работы с кодом в этом репозитории.

## Что это за проект

Простой Python-скрипт для отправки уведомлений о результатах тестов в Telegram. Парсит **JUnit XML**-отчёты, считает статистику и шлёт сообщение. Подключается к любой CI/CD (GitLab, GitHub Actions, etc).

**Главный файл:** `notify_telegram.py` — всё в одном, внешних зависимостей только `requests`.

**Архитектура:** procedural style, функции:
- `parse_junit_xml()` — парсит один файл
- `collect_reports()` — находит все XML по паттерну
- `format_message()` — собирает Markdown-сообщение
- `send_telegram_message()` — ходит в Telegram API
- `main()` — CLI с argparse

## Разработка

### Установка
```bash
pip install requests
```

### Запуск локально
```bash
# Проверка (dry-run)
python3 notify_telegram.py --junit-dir ./artifacts --telegram-token "токен" --telegram-chat "чат" --pipeline-url "https://..." --env "DEV" --dry-run

# Настоящая отправка
python3 notify_telegram.py --junit-dir ./artifacts --telegram-token "токен" --telegram-chat "чат" --pipeline-url "https://..." --env "PROD"
```

### Docker
```bash
docker build -t autotest-notifier:latest .
docker push registry/autotest-notifier:latest
```

### Тестирование изменений
Нет unit-тестов. Тестируй через `--dry-run` с реальными или тестовыми XML-файлами. П拥май, что меняешь:
- Формат сообщения (评审ит команду)
- Логику подсчёта (проверяй разными XML shape)
- Обработку ошибок (подавай кривые XML, смотри что происходит)

## Важные детали

**Парсинг JUnit:**
- Использует `root.findall('.//testcase')` — это важно, чтобы правильно считать вложенные suites.
- `passed = total - failures - skipped`
- В провальные записывает `classname::name`, если classname есть.

**Сообщение:**
- Markdown parse mode.
- Показывает до 10 провальных тестов, остальные сокращает "... и encore N".
- Хэштег `#autotests` (можно изменить на свой).

**Telegram API:**
- `sendMessage` endpoint.
- Поддерживает `message_thread_id` для топиков.
- Таймаут 30 секунд.
- При ошибке отправки пишет в stderr и exit(1).

**Аргументы:**
- Обязательные: `--telegram-token`, `--telegram-chat`, `--pipeline-url`
- Опциональные: `--junit-dir`, `--pattern`, `--telegram-topic`, `--env`, `--dry-run`
- `--pattern` по умолчанию `*.xml` — настрой под свои нужды (например, `*results.xml`).

## Структура репо

```
.
├── notify_telegram.py   # весь код здесь
├── Dockerfile           # сборка python:3.11-alpine + requests
├── README.md            # документация для пользователей
├── .gitignore           # python + ide + artifacts
└── CLAUDE.md            # этот файл
```

## Если что-то сломалось

1. Проверь, что XML-файлы валидные (не пустые, есть `<testcase>`).
2. Запусти с `--dry-run` — увидишь, что получится.
3. Добавь `print()` для дебага, но Afterwards удали (или оставь если полезно).
4. Не меняй аргументы CLI без необходимости — они уже используются в CI.

## Что можно улучшить (если хочется)

- Unit-тесты для парсера XML (sample fixtures).
- Валидация аргументов (token format, chat_id format).
- Опция отправки только если failures > 0 (режим "только при падениях").
- Поддержка JSON-отчётов (помимо JUnit XML).
- Конфиг-файл (YAML/TOML) вместо длинных CLI аргументов.
- Rate limiting/retry logic для Telegram API.

Но для базового использования текущего кода достаточно.

Удачи!
