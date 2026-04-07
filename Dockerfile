FROM python:3.12-slim as builder

RUN apt-get update && apt-get install -y build-essential python3-dev && rm -rf /var/lib/apt/lists/*

WORKDIR /smm-bot
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.12-slim

RUN apt-get update && apt-get install -y busybox gosu && rm -rf /var/lib/apt/lists/*

RUN groupadd -r botuser && useradd -r -g botuser -d /smm-bot -m botuser

WORKDIR /smm-bot

COPY --from=builder /usr/local/lib/python3.12/site-packages/ /usr/local/lib/python3.12/site-packages/
COPY --from=builder /usr/local/bin/ /usr/local/bin/

COPY --chown=botuser:botuser main.py .
COPY --chown=botuser:botuser src/ ./src/

RUN mkdir -p /smm-bot/data /smm-bot/logs /smm-bot/config /smm-bot/input && \
    chown -R botuser:botuser /smm-bot

COPY --chown=botuser:botuser crontab ./crontab
RUN mkdir -p /var/spool/cron/crontabs && \
    cat /smm-bot/crontab > /var/spool/cron/crontabs/botuser && \
    chmod 600 /var/spool/cron/crontabs/botuser && \
    chown root:root /var/spool/cron/crontabs/botuser

COPY --chown=botuser:botuser entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["busybox", "crond", "-f", "-l", "8", "-L", "/smm-bot/logs/crond.log", "-c", "/var/spool/cron/crontabs"]
