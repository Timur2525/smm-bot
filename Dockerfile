FROM python:3.12-slim
WORKDIR /smm-bot

RUN apt-get update && apt-get install -y \
    cron \
    libnss3 \
    libnspr4 \
    build-essential \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .
COPY src/ ./src/

RUN mkdir -p /smm-bot/data /smm-bot/logs /smm-bot/config /smm-bot/input

RUN date "+%Y-%m-%d %H:%M:%S%z" > /smm-bot/input/last_date.txt

COPY crontab /etc/cron.d/app-cron
RUN chmod 0644 /etc/cron.d/app-cron && \
    crontab /etc/cron.d/app-cron && \
    touch /var/log/cron.log

CMD cron && tail -f /var/log/cron.log