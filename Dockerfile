FROM python:3.11-alpine

RUN pip install --no-cache-dir requests

WORKDIR /app

COPY notify_telegram.py /app/

ENTRYPOINT ["python", "/app/notify_telegram.py"]

# Build: docker build -t autotest-notifier:latest .
# Run: docker run --rm -v $(pwd)/artifacts:/app/artifacts autotest-notifier:latest --junit-dir /app/artifacts --telegram-token "..."
