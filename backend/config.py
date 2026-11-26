import os
from pathlib import Path
from dotenv import load_dotenv

# Base directories
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

# Load .env file explicitly from project root, backend folder, and current working directory
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env")
load_dotenv()
ARTIFACTS_DIR = Path(os.getenv("ARTIFACTS_DIR", PROJECT_ROOT / "artifacts"))

# Model and Preprocessor paths
CHECKPOINT_PATH = Path(os.getenv("CHECKPOINT_PATH", ARTIFACTS_DIR / "checkpoints" / "best_model.pt"))
PREPROCESSOR_PATH = Path(os.getenv("PREPROCESSOR_PATH", ARTIFACTS_DIR / "preprocessor.joblib"))
LABEL_ENCODER_PATH = Path(os.getenv("LABEL_ENCODER_PATH", ARTIFACTS_DIR / "label_encoder.joblib"))
TOKENIZER_NAME = os.getenv("TOKENIZER_NAME", "distilbert/distilbert-base-uncased")

# LLM & Cloud Inference Engine Configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto")

# Primary Cloud Inference Engine
CLOUD_API_KEY = os.getenv("CLOUD_API_KEY", os.getenv("AI_API_KEY", os.getenv("GEMINI_API_KEY", "")))
CLOUD_MODEL = os.getenv("CLOUD_MODEL", os.getenv("AI_MODEL", os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")))

# Backward-compatibility aliases
GEMINI_API_KEY = CLOUD_API_KEY
GEMINI_MODEL = CLOUD_MODEL

# Mistral AI
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
MISTRAL_MODEL = os.getenv("MISTRAL_MODEL", "mistral-small-latest")
MISTRAL_BASE_URL = os.getenv("MISTRAL_BASE_URL", "https://api.mistral.ai/v1")

# Inference settings
DEVICE = os.getenv("DEVICE", "cuda" if os.getenv("USE_CUDA", "true").lower() == "true" and os.name != "nt" else "cpu")
MAX_TEXT_LENGTH = int(os.getenv("MAX_TEXT_LENGTH", "128"))

# Hugging Face Model for Indian Legal Assistant
HF_TOKEN = os.getenv("HF_TOKEN", os.getenv("HUGGINGFACE_API_KEY", ""))
HF_MODEL_NAME = os.getenv("HF_MODEL_NAME", "kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2")
HF_ROUTER_URL = os.getenv(
    "HF_ROUTER_URL",
    f"https://router.huggingface.co/hf-inference/models/{HF_MODEL_NAME}"
)
