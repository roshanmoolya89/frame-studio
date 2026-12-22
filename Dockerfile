FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    TTS_ENGINE=auto \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg espeak-ng \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./

RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install --with-deps chromium \
    && useradd --create-home --uid 10001 app \
    && mkdir -p /app/outputs \
    && chown -R app:app /app /ms-playwright

COPY --chown=app:app app.py index.html library.html video.html sample.mp4 ./
COPY --chown=app:app pipeline ./pipeline
COPY --chown=app:app examples ./examples

USER app
EXPOSE 8765

CMD ["python", "app.py"]
