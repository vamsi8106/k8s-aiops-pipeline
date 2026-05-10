from transformers import AutoModelForCausalLM, AutoTokenizer
from src.logger import get_logger
from config import MODEL_PATH, MAX_NEW_TOKENS_DEFAULT

logger = get_logger(__name__)

_tokenizer = None
_model = None


def load_model():
    global _tokenizer, _model
    logger.info(f"Loading model from {MODEL_PATH}")
    _tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
    _model = AutoModelForCausalLM.from_pretrained(MODEL_PATH, torch_dtype="auto", device_map="auto")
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
