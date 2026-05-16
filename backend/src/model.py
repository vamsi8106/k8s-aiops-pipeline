from pathlib import Path
from transformers import AutoModelForCausalLM, AutoTokenizer
from src.logger import get_logger
from config import MODEL_PATH, MAX_NEW_TOKENS_DEFAULT

logger = get_logger(__name__)

HF_MODEL_ID = "Qwen/Qwen3-0.6B"

_tokenizer = None
_model = None


def load_model():
    global _tokenizer, _model

    if Path(MODEL_PATH).exists():
        logger.info(f"Loading model from local path: {MODEL_PATH}")
        model_id = MODEL_PATH
        extra = {"local_files_only": True}
    else:
        logger.info(f"Local path not found, downloading from HuggingFace: {HF_MODEL_ID}")
        model_id = HF_MODEL_ID
        extra = {}

    _tokenizer = AutoTokenizer.from_pretrained(model_id, **extra)
    _model = AutoModelForCausalLM.from_pretrained(
        model_id, torch_dtype="auto", device_map="auto", **extra
    )
    logger.info("Model loaded successfully")


def get_tokenizer():
    return _tokenizer


def get_model():
    return _model


def generate(prompt: str, max_new_tokens: int = MAX_NEW_TOKENS_DEFAULT, enable_thinking: bool = True) -> dict:
    tokenizer = get_tokenizer()
    model = get_model()

    messages = [{"role": "user", "content": prompt}]
    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=enable_thinking,
    )
    inputs = tokenizer([text], return_tensors="pt").to(model.device)

    output_ids = model.generate(**inputs, max_new_tokens=max_new_tokens)
    output_ids = output_ids[0][len(inputs.input_ids[0]):].tolist()

    try:
        index = len(output_ids) - output_ids[::-1].index(151668)
    except ValueError:
        index = 0

    thinking = tokenizer.decode(output_ids[:index], skip_special_tokens=True).strip("\n")
    content = tokenizer.decode(output_ids[index:], skip_special_tokens=True).strip("\n")

    logger.info(f"Generated response for prompt: {prompt[:60]}...")
    return {"thinking": thinking, "content": content}
