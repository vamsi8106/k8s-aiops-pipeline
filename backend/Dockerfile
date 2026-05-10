FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
# Install CPU-only torch first to avoid bundling 6GB of CUDA libs into the image.
# GPU access is handled by the host nvidia runtime (--gpus all).
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/logs

ENV MODEL_PATH=/app/models/Qwen3-0.6B
ENV HOST=0.0.0.0
ENV PORT=8000
ENV LOG_LEVEL=INFO
ENV MAX_NEW_TOKENS_DEFAULT=512

EXPOSE 8003

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
