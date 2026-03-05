# Telegram-уведомления по результатам тестов

Простой скрипт для отправки в Telegram сводки по результатам тестов. Работает с **JUnit XML** отчётами — парсит файлы, считает статистику и формирует сообщение.

## Что входит

- `notify_telegram.py` — основной скрипт, всё работает из одного файла
- `Dockerfile` — для сборки контейнера
- `.gitignore` — соответствующие исключения

## Как использовать

### Быстрый старт

Установите зависимость:

```bash
pip install requests
```

Запуск в режиме проверки (сообщение не отправляется):

```bash
python3 notify_telegram.py \
  --junit-dir ./artifacts \
  --telegram-token "ВАШ_ТОКЕН_БОТА" \
  --telegram-chat "ИД_ЧАТА" \
  --pipeline-url "https://ci.example.com/pipeline/123" \
  --env "Development" \
  --dry-run
```

Реальная отправка:

```bash
python3 notify_telegram.py \
  --junit-dir ./artifacts \
  --telegram-token "ВАШ_ТОКЕН_БОТА" \
  --telegram-chat "ИД_ЧАТА" \
  --pipeline-url "https://ci.example.com/pipeline/123" \
  --env "Production"
```

### Интеграция с CI/CD

**GitLab CI/CD**

```yaml
notify:tests:
  stage: deploy
  image: autotest-notifier:latest  # или собственный образ
  needs:
    - run:tests
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event" ||
          $CI_COMMIT_BRANCH == "main"
  script:
    - |
      python notify_telegram.py \
        --junit-dir ./artifacts \
        --telegram-token "$TELEGRAM_BOT_TOKEN" \
        --telegram-chat "$TELEGRAM_CHAT_ID" \
        --pipeline-url "$CI_PIPELINE_URL" \
        --env "$CI_COMMIT_BRANCH_NAME"
```

**GitHub Actions**

```yaml
- name: Уведомление в Telegram
  run: |
    python notify_telegram.py \
      --junit-dir ./test-results \
      --telegram-token "${{ secrets.TELEGRAM_BOT_TOKEN }}" \
      --telegram-chat "${{ secrets.TELEGRAM_CHAT_ID }}" \
      --pipeline-url "${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}" \
      --env "${{ github.ref_name }}"
```

## Параметры командной строки

| Параметр | Обязательный | По умолчанию | Что делает |
|----------|--------------|--------------|------------|
| `--junit-dir` | нет | `.` | Папка с JUnit XML файлами |
| `--pattern` | нет | `*.xml` | Шаблон для поиска файлов (например, `*report.xml`) |
| `--telegram-token` | **да** | — | Токен бота от @BotFather |
| `--telegram-chat` | **да** | — | ID чата (число, например `-100123456789`) |
| `--telegram-topic` | нет | — | ID топика для форум-групп |
| `--pipeline-url` | **да** | — | Ссылка на пайплайн/ран |
| `--env` | нет | `unknown` | Название окружения (DEV, staging, prod) |
| `--dry-run` | нет | — | Просто показать, что отправит, без отправки |

## Как это работает

1. Скрипт рекурсивно ищет XML-файлы по указанной папке
2. Каждый файл парсится как JUnit отчёт:
   - считает все `<testcase>` — это общее количество тестов
   - находит `<failure>` или `<error>` — проваленные
   - находит `<skipped>` — пропущенные
   - успешные = общее - проваленные - пропущенные
3. Суммирует статистику по всем файлам
4. Формирует сообщение в Markdown
5. Отправляет в Telegram через Bot API

Сообщение выглядит примерно так:

```
❌ *Tests: Production*

Всего: 55
✅ Успешно: 2
❌ С ошибкой: 53

*Тесты с ошибками:*
• "LoginTest::test_valid_credentials"
• "CheckoutTest::test_payment_failed"
  ... и encore 41

🔗 [Pipeline](https://ci.example.com/pipeline/123)
```

## Docker

Сборка образа:

```bash
docker build -t autotest-notifier:latest .
```

Запуск в контейнере:

```bash
docker run --rm \
  -v $(pwd)/artifacts:/app/artifacts \
  -e TELEGRAM_BOT_TOKEN="токен" \
  autotest-notifier:latest \
  --junit-dir /app/artifacts \
  --telegram-token "$TELEGRAM_BOT_TOKEN" \
  --telegram-chat "$TELEGRAM_CHAT_ID" \
  --pipeline-url "https://ci.example.com/pipeline/123" \
  --env "Production"
```

## Настройка бота в Telegram

1. Напишите @BotFather, создайте нового бота через `/newbot`, получите токен
2. Добавьте бота в чат/группу, где будут приходить уведомления
3. Получите ID чата:
   - Напишите боту в чат любое сообщение
   - Запросите обновления: `curl "https://api.telegram.org/botВАШ_ТОКЕН/getUpdates"`
   - В ответе найдите `"chat":{"id":-100...}` — это и есть ID
4. Для топиков в форум-группах: получите `message_thread_id` из тех же обновлений

## Что нужно знать

- **Формат файлов:** Работает именно с **JUnit XML** (expects `<testcase>`, `<failure>`, `<skipped>` теги).
- **Парсинг:** Использует стандартный модуль `xml.etree.ElementTree`, поэтому зависимости минимальны — только `requests` для Telegram API.
- **Названия тестов:** В провальных собирает `classname::name`, чтобы легко найти тест в коде.
- **Ошибки парсинга:** Файлы, которые не удалось распарсить, просто пропускаются с предупреждением в stderr.
- **Куда жаловаться:** Если что-то сломалось — сначала проверьте, что XML-файлы валидные и содержат теги `<testcase>`.

## Для разработки

Изменяйте `notify_telegram.py` как нужно, потом пересоберите Docker-образ и залейте его в свой registry.

```bash
docker build -t registry.example.com/yourname/autotest-notifier:latest .
docker push registry.example.com/yourname/autotest-notifier:latest
```

Тестировать изменения можно через `--dry-run`, это безопасно.

## Требования

- Python 3.9 или новее
- Библиотека `requests`

## Лицензия

MIT — используйте где угодно, что угодно. Приятного использования!
