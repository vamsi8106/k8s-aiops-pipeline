from contextlib import asynccontextmanager
from fastapi import FastAPI
import uvicorn
from src.model import load_model
from src.logger import get_logger
from api.routes import router
from config import HOST, PORT

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up — loading model...")
    load_model()
    yield
    logger.info("Shutting down")


app = FastAPI(title="Qwen3 Inference API", lifespan=lifespan)
app.include_router(router)

if __name__ == "__main__":
    uvicorn.run("main:app", host=HOST, port=PORT, reload=False)
