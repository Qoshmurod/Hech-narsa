FROM python:3.12-slim

# LibreOffice converts .doc, .xls, .ppt, .rtf and OpenDocument files.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libreoffice-writer-nogui libreoffice-calc-nogui libreoffice-impress-nogui \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 bot
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot ./bot

USER bot
ENV HOME=/home/bot PYTHONUNBUFFERED=1
CMD ["python", "-m", "bot"]
