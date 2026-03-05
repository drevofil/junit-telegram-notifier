# Autotest Telegram Notifier

Docker-образ с Python-скриптом для отправки уведомлений о результатах автотестов в Telegram. Открытый проект для интеграции с любой CI/CD системой.

## 📦 Contains

- `notify_telegram.py` — основной скрипт
- `Dockerfile` — сборка образа `autotest-notifier:latest`
- `metadata.conf` — метаданные образа для CI (опционально)

## 🚀 Usage

### Локальный запуск (разработка)

```bash
# Установите зависимости
pip install requests

# Сухой прогон (dry-run) — посмотреть, что будет отправлено
python3 notify_telegram.py \
  --junit-dir ./artifacts \
  --telegram-token "$TELEGRAM_BOT_TOKEN" \
  --telegram-chat "$TELEGRAM_CHAT_ID" \
  --pipeline-url "$CI_PIPELINE_URL" \
  --env "Development" \
  --dry-run

# Фактическая отправка
python3 notify_telegram.py \
  --junit-dir ./artifacts \
  --telegram-token "$TELEGRAM_BOT_TOKEN" \
  --telegram-chat "$TELEGRAM_CHAT_ID" \
  --pipeline-url "$CI_PIPELINE_URL" \
  --env "Production"
```

### В GitLab CI/CD

```yaml
notify:autotest:
  stage: deploy
  image: docker.io/yourusername/autotest-notifier:latest  # или используйте кастомный образ
  needs:
    - run:tests
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event" ||
          $CI_COMMIT_BRANCH == "main" ||
          $CI_PIPELINE_SOURCE == "schedule"
  script:
    - |
      notify_telegram.py \
        --junit-dir ./artifacts \
        --telegram-token "$TELEGRAM_BOT_TOKEN" \
        --telegram-chat "$TELEGRAM_CHAT_ID" \
        --pipeline-url "$CI_PIPELINE_URL" \
        --env "$CI_COMMIT_BRANCH"
```

### В GitHub Actions

```yaml
- name: Send Telegram notification
  run: |
    python notify_telegram.py \
      --junit-dir ./test-results \
      --telegram-token "${{ secrets.TELEGRAM_BOT_TOKEN }}" \
      --telegram-chat "${{ secrets.TELEGRAM_CHAT_ID }}" \
      --pipeline-url "${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}" \
      --env "${{ github.ref_name }}"
```

## 📝 Arguments

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--junit-dir` | no | `.` | Directory containing JUnit XML reports |
| `--pattern` | no | `*.xml` | Glob pattern to find XML files (e.g., `*report.xml`) |
| `--telegram-token` | **yes** | — | Bot token from @BotFather |
| `--telegram-chat` | **yes** | — | Chat ID (numeric, e.g., `-100123456789`) |
| `--telegram-topic` | no | — | Topic ID for forum groups (optional) |
| `--pipeline-url` | **yes** | — | Pipeline URL (GitLab CI, GitHub Actions, etc.) |
| `--env` | no | `unknown` | Environment name (DEV, Staging, Production, etc.) |
| `--dry-run` | no | — | Print message without sending |

## 🔍 How it works

1. Ищет все XML-файлы в указанной директории (рекурсивно) по паттерну `--pattern`
2. Парсит каждый файл как JUnit XML, подсчитывает тесты:
   - `total` = количество `<testcase>`
   - `passed` = `total - failures - skipped`
   - `failures` = тесты с `<failure>` или `<error>`
   - `skipped` = тесты с `<skipped>`
3. Агрегирует статистику по всем файлам
4. Формирует сообщение в Markdown-разметке
5. Отправляет в Telegram через Bot API

## 📊 Message format

```
❌ *Autotest: Production*

Всего: 55
✅ Успешно: 2
❌ С ошибкой: 53

*Провальные тесты:*
• "SuiteName::Test case name"
• "AnotherSuite::Another test"
  ... и encore 41

🔗 [Pipeline](https://ci.example.com/pipeline/123)

```

## 🛠️ Development

```bash
# Build Docker image
docker build -t autotest-notifier:latest .

# Push to registry (requires auth)
docker push docker.io/yourusername/autotest-notifier:latest
```

Dockerfile копирует `notify_telegram.py` и устанавливает `requests`. Запуск через `python notify_telegram.py`.

## 📋 Requirements

- Python 3.9+
- `requests` library

## 🤖 Telegram Bot setup

1. Открой @BotFather в Telegram
2. `/newbot` → создай бота, получи токен
3. Добавь бота в чат/группу
4. Получи Chat ID:
   - Добавь бота в чат
   - Отправь любое сообщение
   - Запроси updates: `curl "https://api.telegram.org/bot<TOKEN>/getUpdates"`
   - Найди `"chat":{"id":-100...}` в ответе
5. Для топиков (forum groups): получи `message_thread_id` из updates

## 📁 Repository structure

```
autotest-notifier/
├── notify_telegram.py   # Main script - all logic here
├── Dockerfile           # Container definition (python:3.11-alpine)
├── README.md            # This file
└── .gitignore          # Git ignore file
```

## 🔗 Contributing

Feel free to open issues and pull requests! This is an open-source project.

## 📄 License

MIT License - feel free to use in your projects.
