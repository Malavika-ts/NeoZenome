FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY apps/ai-services/requirements.txt ./requirements.txt

RUN pip install --no-cache-dir -r requirements.txt

COPY apps/ai-services/app ./app

RUN useradd --create-home --uid 1000 rxos \
    && chown -R rxos:rxos /app

USER rxos

EXPOSE 8090

ENV PORT=8090

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
