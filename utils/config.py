import json
import os
from pathlib import Path
from typing import Optional

APP_NAME = "mc-crash-analyzer"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "config.json"
DATA_DIR = CONFIG_DIR / "data"
KNOWLEDGE_DB = DATA_DIR / "knowledge.db"


def _default_config() -> dict:
    return {
        "openai_api_key": "",
        "openai_base_url": "https://api.openai.com/v1",
        "openai_model": "gpt-4o",
        "anthropic_api_key": "",
        "anthropic_model": "claude-sonnet-4-20250514",
        "deepseek_api_key": "",
        "deepseek_base_url": "https://api.deepseek.com/v1",
        "deepseek_model": "deepseek-v4-pro",
        "ai_provider": "deepseek",
        "enable_web_search": True,
        "enable_ai_analysis": False,
        "temp_dir": os.environ.get("TEMP", ""),
        "language": "zh_CN",
    }


def ensure_dirs():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(_default_config(), f, indent=2, ensure_ascii=False)


def load_config() -> dict:
    ensure_dirs()
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        default = _default_config()
        for k, v in default.items():
            cfg.setdefault(k, v)
        return cfg
    except (FileNotFoundError, json.JSONDecodeError):
        return _default_config()


def save_config(cfg: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def get_ai_config() -> dict:
    cfg = load_config()
    provider = cfg.get("ai_provider", "deepseek")
    if provider == "anthropic":
        return {
            "provider": "anthropic",
            "api_key": cfg.get("anthropic_api_key", ""),
            "model": cfg.get("anthropic_model", "claude-sonnet-4-20250514"),
        }
    if provider == "deepseek":
        return {
            "provider": "openai",
            "api_key": cfg.get("deepseek_api_key", ""),
            "base_url": cfg.get("deepseek_base_url", "https://api.deepseek.com/v1"),
            "model": cfg.get("deepseek_model", "deepseek-v4-pro"),
        }
    return {
        "provider": "openai",
        "api_key": cfg.get("openai_api_key", ""),
        "base_url": cfg.get("openai_base_url", "https://api.openai.com/v1"),
        "model": cfg.get("openai_model", "gpt-4o"),
    }
