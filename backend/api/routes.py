from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from src.model import generate
from src.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api", tags=["inference"])


class InferenceRequest(BaseModel):
    prompt: str
    max_new_tokens: int = 512
    enable_thinking: bool = True


class InferenceResponse(BaseModel):
    thinking: str
    content: str


@router.post("/generate", response_model=InferenceResponse)
def run_inference(request: InferenceRequest):
    if not request.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")
    logger.info(f"Received inference request: {request.prompt[:60]}")
    result = generate(request.prompt, request.max_new_tokens, request.enable_thinking)
    return result


@router.get("/health")
def health():
    return {"status": "ok"}
