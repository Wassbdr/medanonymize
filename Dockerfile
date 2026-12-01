FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY pyproject.toml README.md LICENSE ./
COPY medanonymize/ medanonymize/
RUN pip install --no-cache-dir --no-deps . \
    && useradd --create-home --uid 10001 medanon

ENV MEDANONYMIZE_MODE=rules OMP_THREAD_LIMIT=1
USER medanon
WORKDIR /work
ENTRYPOINT ["medanonymize"]
CMD ["--help"]
