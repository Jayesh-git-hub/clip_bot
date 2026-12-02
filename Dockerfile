FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CLIPBOT_DATA_DIR=/app/data

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    fonts-dejavu-core \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY assets ./assets
COPY core ./core
COPY app_ui.py auth_youtube.py check_deps.py clipper.py config.py \
     formatter.py main.py monitor.py storage_manager.py uploader.py worker.py ./

RUN mkdir -p /app/data/clips /app/data/shorts /app/data/logs \
    && python check_deps.py

EXPOSE 8501

CMD ["streamlit", "run", "app_ui.py", "--server.address", "0.0.0.0", "--server.port", "8501", "--server.headless", "true"]
