# Qwen3 Inference API

FastAPI backend serving the Qwen3-0.6B model with thinking mode support.

## Project Structure

```
backend/
├── main.py              # App entry point
├── config.py            # Settings (overridable via env vars)
├── requirements.txt
├── Dockerfile
├── src/
│   ├── model.py         # Model loading and inference
│   └── logger.py        # Logging setup
├── api/
│   └── routes.py        # API routes
├── models/              # Model weights (not committed)
│   └── Qwen3-0.6B/
└── logs/                # Log files (not committed)
```

## Running Locally

### 1. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate        # Linux/Mac
.venv\Scripts\activate           # Windows
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Download the model

```bash
python -c "
from huggingface_hub import snapshot_download
snapshot_download(repo_id='Qwen/Qwen3-0.6B', local_dir='models/Qwen3-0.6B')
"
```

### 4. Start the server

```bash
uvicorn main:app --host 0.0.0.0 --port 8003
```

API will be available at `http://localhost:8003`.

Once running, verify with:

```bash
# Health check
curl http://localhost:8003/api/health

# Generate (test inference)
curl -X POST http://localhost:8003/api/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is Kubernetes?"}'

# Interactive docs
open http://localhost:8003/docs
```

---

## Running with Docker

The image uses CPU-only PyTorch to keep the image size small (~1.5GB instead of ~8GB).
CUDA is not bundled — GPU access is handled by the host nvidia runtime at run time.

### 1. Build the image

```bash
docker build -t qwen3-backend .
```

### 2. Run the container (CPU)

The model must be mounted since it is excluded from the image via `.dockerignore`.

```bash
docker run -p 8003:8003 \
  -v $(pwd)/models:/app/models \
  qwen3-backend
```

### 3. Run the container (GPU)

Requires [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html) installed on the host.

```bash
docker run -p 8003:8003 --gpus all \
  -v $(pwd)/models:/app/models \
  qwen3-backend
```

### Optional: override settings via environment variables

```bash
docker run -p 8003:8003 \
  -v $(pwd)/models:/app/models \
  -e LOG_LEVEL=DEBUG \
  -e MAX_NEW_TOKENS_DEFAULT=256 \
  qwen3-backend
```

### Why is the image small?

Installing plain `torch` pulls in ~6GB of bundled CUDA libraries (cublas, cudnn, cufft, etc.).
The Dockerfile installs the CPU-only wheel first, then the rest of the requirements, keeping the image lean.
For GPU inference, the host provides CUDA via `--gpus all` — no need to bake it into the image.

---

## API Reference

### Health check

```
GET /api/health
```

```json
{ "status": "ok" }
```

### Run inference

```
POST /api/generate
```

**Request body:**

```json
{
  "prompt": "What is Kubernetes?",
  "max_new_tokens": 512,
  "enable_thinking": true
}
```

**Response:**

```json
{
  "thinking": "...",
  "content": "..."
}
```

### Interactive docs

Swagger UI available at `http://localhost:8003/docs`.

---

## Configuration

All settings can be overridden with environment variables or a `.env` file.

| Variable | Default | Description |
|---|---|---|
| `MODEL_PATH` | `./models/Qwen3-0.6B` | Path to local model weights |
| `HOST` | `0.0.0.0` | Server host |
| `PORT` | `8003` | Server port |
| `LOG_LEVEL` | `INFO` | Logging level |
| `MAX_NEW_TOKENS_DEFAULT` | `512` | Default token limit for generation |
