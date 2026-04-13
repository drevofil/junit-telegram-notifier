# Autotest Telegram Notifier

Docker-образ с Python-скриптом для отправки уведомлений о результатах автотестов в Telegram и/или Yandex Messenger.

## 📦 Состав

- `notify.py` — основной скрипт
- `Dockerfile` — сборка образа 

## 🚀 Использование

### Локальный запуск (разработка)

```bash
# Установка зависимостей
pip install requests

# Сухой прогон (dry-run) — просмотр сообщения без отправки
python3 notify.py \
  --junit-dir ./artifacts \
  --pipeline-url "$CI_PIPELINE_URL" \
  --env "Deploy in DEV" \
  --dry-run

# Только Telegram
TELEGRAM_ENABLED=1 python3 notify.py \
  --junit-dir ./artifacts \
  --telegram-token "$TELEGRAM_BOT_TOKEN" \
  --telegram-chat "$TELEGRAM_CHAT_ID" \
  --telegram-thread "$TELEGRAM_THREAD_ID" \
  --pipeline-url "$CI_PIPELINE_URL" \
  --env "Pre-prod"

# Только Yandex Messenger
YAMESSENGER_ENABLED=1 python3 notify.py \
  --junit-dir ./artifacts \
  --yandex-token "$YANDEX_BOT_TOKEN" \
  --yandex-chat "$YANDEX_CHAT_ID" \
  --yandex-thread "$YANDEX_THREAD_ID" \
  --pipeline-url "$CI_PIPELINE_URL" \
  --env "Pre-prod"

# Оба канала одновременно
TELEGRAM_ENABLED=1 YAMESSENGER_ENABLED=1 python3 notify.py \
  --junit-dir ./artifacts \
  --telegram-token "$TELEGRAM_BOT_TOKEN" \
  --telegram-chat "$TELEGRAM_CHAT_ID" \
  --yandex-token "$YANDEX_BOT_TOKEN" \
  --yandex-chat "$YANDEX_CHAT_ID" \
  --pipeline-url "$CI_PIPELINE_URL" \
  --env "CI"
```

### В GitLab CI/CD

```yaml
notify:autotest:
  stage: deploy
  image: autotest-notifier:latest
  needs:
    - run:autotest-dev
    - run:autotest-postprod
    - run:autotest-nightly
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event" ||
          $CI_COMMIT_BRANCH == "master" ||
          $CI_PIPELINE_SOURCE == "schedule"
  variables:
    TELEGRAM_ENABLED: "1"
    YAMESSENGER_ENABLED: "1"
  script:
    - |
      notify.py \
        --junit-dir . \
        --telegram-token "$TELEGRAM_BOT_TOKEN" \
        --telegram-chat "$TELEGRAM_CHAT_ID" \
        --telegram-thread "$TELEGRAM_THREAD_ID" \
        --yandex-token "$YANDEX_BOT_TOKEN" \
        --yandex-chat "$YANDEX_CHAT_ID" \
        --yandex-thread "$YANDEX_THREAD_ID" \
        --pipeline-url "$CI_PIPELINE_URL" \
        --env "${CI_COMMIT_BRANCH:-nightly-${AUTOTEST_NIGHTLY_ENV:-dev}}"
```

## 🔐 Переменные окружения

Канал отправки активируется **только** если соответствующая переменная `*_ENABLED` установлена в `1`, `true`, `yes` или `on`. Наличие токена или chat_id без флага `_ENABLED` не приводит к отправке.

| Переменная | Обязательная | Приоритет | Описание |
|------------|--------------|-----------|----------|
| `TELEGRAM_ENABLED` | нет | канал включается только при наличии | Включает отправку в Telegram |
| `YAMESSENGER_ENABLED` | нет | канал включается только при наличии | Включает отправку в Yandex Messenger |
| `TELEGRAM_BOT_TOKEN` | да*, если Telegram включен | аргумент > env | Токен бота от @BotFather |
| `TELEGRAM_CHAT_ID` | да*, если Telegram включен | аргумент > env | Идентификатор чата (числовой) |
| `TELEGRAM_THREAD_ID` | нет | аргумент > env | `message_thread_id` для тем в группах |
| `YANDEX_BOT_TOKEN` | да*, если Yandex включен | аргумент > env | OAuth-токен бота Yandex Messenger |
| `YANDEX_CHAT_ID` | да* (или `YANDEX_LOGIN`), если Yandex включен | аргумент > env | ID группового чата в формате `0/0/...` |
| `YANDEX_LOGIN` | да* (или `YANDEX_CHAT_ID`), если Yandex включен | аргумент > env | Логин пользователя для личных сообщений |
| `YANDEX_THREAD_ID` | нет | аргумент > env | `thread_id` для отправки в тред |
| `YANDEX_REPLY_MESSAGE_ID` | нет | аргумент > env | ID сообщения для ответа (Yandex) |

\* — обязательна только если соответствующий канал включён через `*_ENABLED`.

**Приоритет параметров**: аргументы командной строки имеют приоритет над переменными окружения. Если аргумент не передан, скрипт пытается прочитать значение из соответствующей env-переменной.

## 📝 Аргументы

| Аргумент | Обязательный | Значение по умолчанию | Описание |
|----------|--------------|----------------------|----------|
| `--junit-dir` | нет | `.` | Директория с отчётами JUnit XML (поиск рекурсивный) |
| `--pattern` | нет | `*.xml` | Glob-паттерн для поиска XML-файлов (например, `*report.xml`) |
| `--telegram-token` | да*, если Telegram включен | — | Токен бота от @BotFather |
| `--telegram-chat` | да*, если Telegram включен | — | Идентификатор чата (числовой) |
| `--telegram-thread` | нет | — | `message_thread_id` для тем в группах с форумом |
| `--yandex-token` | да*, если Yandex включен | — | OAuth-токен бота Yandex Messenger |
| `--yandex-chat` | да* (или `--yandex-login`), если Yandex включен | — | ID группового чата (`0/0/...`) |
| `--yandex-login` | да* (или `--yandex-chat`), если Yandex включен | — | Логин пользователя для личных сообщений |
| `--yandex-thread` | нет | — | `thread_id` для отправки в тред (Yandex) |
| `--yandex-reply` | нет | — | `reply_message_id` для ответа на сообщение (Yandex) |
| `--pipeline-url` | **да** | — | Ссылка на пайплайн GitLab |
| `--env` | нет | `unknown` | Название окружения (DEV, Pre-prod и т.д.) |
| `--append` | нет | — | Дополнительный текст в конце сообщения (Markdown для Telegram, plain text для Yandex) |
| `--dry-run` | нет | — | Вывод сообщения без отправки |

\* — обязательность зависит от включения канала через `*_ENABLED`.

## 🔍 Принцип работы

1. Рекурсивный поиск всех XML-файлов в указанной директории по паттерну `--pattern`
2. Парсинг каждого файла как JUnit XML, подсчёт тестов:
   - `total` = количество элементов `<testcase>`
   - `passed` = `total - failures - skipped`
   - `failures` = тесты с элементами `<failure>` или `<error>`
   - `skipped` = тесты с элементом `<skipped>`
3. Агрегация статистики по всем файлам
4. Формирование сообщения:
   - Для Telegram — с разметкой Markdown
   - Для Yandex Messenger — plain text (разметка удаляется)
5. Отправка во все каналы, для которых:
   - Установлен флаг `*_ENABLED=1`
   - Предоставлены обязательные параметры (токен + chat_id или login)
6. Скрипт завершается с кодом `1`, если не удалось отправить ни в один включённый канал

## 📊 Формат сообщения

**Telegram (Markdown):**
```
❌ *Autotest: Deploy in DEV*

Всего: 55
✅ Успешно: 2
❌ С ошибкой: 53

*Неуспешные тесты:*
• "SuiteName::Test case name"
• "AnotherSuite::Another test"
  ... и ещё 41

🔗 [Pipeline](https://gitlab.example.com/pipeline/123)
```

**Yandex Messenger (plain text):**
```
❌ Autotest: Deploy in DEV

Всего: 55
Успешно: 2
С ошибкой: 53

Неуспешные тесты:
• "SuiteName::Test case name"
• "AnotherSuite::Another test"
  ... и ещё 41

Pipeline: https://gitlab.example.com/pipeline/123
```

## 🛠️ Разработка

```bash
# Сборка Docker-образа
docker build -t autotest-notifier:latest .

# Отправка в реестр (требуется авторизация)
docker push autotest-notifier:latest
```

Dockerfile копирует `notify.py` и устанавливает зависимость `requests`. Запуск осуществляется через `python3 notify.py`.

## 📋 Требования

- Python 3.9+
- Библиотека `requests`

## 🤖 Настройка бота Telegram

1. Открыть @BotFather в Telegram
2. Выполнить команду `/newbot` для создания бота и получения токена
3. Добавить бота в целевой чат или группу
4. Получить идентификатор чата (Chat ID):
   - Добавить бота в чат
   - Отправить любое сообщение
   - Запросить updates: `curl "https://api.telegram.org/bot<TOKEN>/getUpdates"`
   - Найти поле `"chat":{"id":-100...}` в ответе
5. Для тем (группы с форумом): получить `message_thread_id` из ответа updates

## 🤖 Настройка бота Yandex Messenger

1. Создать бота в [Yandex Messenger for Developers](https://yandex.ru/dev/messenger/bot/)
2. Получить OAuth-токен для авторизации запросов
3. Добавить бота в целевой чат (для групповых сообщений) или определить логин пользователя (для личных)
4. Получить `chat_id` группового чата:
   - Отправить любое сообщение в чат с ботом
   - Получить обновления через API или админ-панель
   - Найти поле `chat_id` в формате `0/0/uuid`
5. Для отправки в тред: получить `thread_id` из метаданных сообщения

## 📁 Структура репозитория

```
devops/images/autotest-notifier/
├── Dockerfile           # Описание образа (Python 3.11 Alpine)
├── metadata.conf        # Метаданные образа для автоматической сборки в CI
├── notify.py   # Основной скрипт
└── README.md            # Данный файл
```