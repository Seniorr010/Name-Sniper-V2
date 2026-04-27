"""
CloudChecker Pro — Configuration & Persistence Layer
Handles JSON-based settings, environment-based secrets, and multi-profile management.
"""

import json
import os
from pathlib import Path

from dotenv import load_dotenv

# ── Project Root & Environment Initialization ───────────────────────────────
import sys
if getattr(sys, 'frozen', False):
    _PROJECT_ROOT = Path(sys.executable).parent
else:
    _PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env")

CONFIG_PATH = _PROJECT_ROOT / "data" / "config.json"

# ── Application Defaults ────────────────────────────────────────────────────
# These values are used if no config.json exists or if keys are missing.
# Note: Azerbaijani ('az') is set as the default language.
DEFAULTS: dict = {
    "username_length": 4,
    "threads": 100,
    "max_concurrent": 50,
    "timeout": 10,
    "rate_limit_delay": 0.1,
    "remove_proxies": True,
    "health_check": True,
    "notifications": True,
    # UI Framework Settings
    "theme": "Dark",
    "language": "az",
    "claim_token": "",
    "auto_claim": False,
    # Username Generation Rules
    "gen_use_letters": True,
    "gen_use_digits": True,
    "gen_use_dot": False,
    "gen_use_underscore": False,
    "gen_custom_chars": "",
}


def _ensure_dirs():
    """Ensures all necessary runtime directories exist in the project root."""
    for d in ("data", "logs", "results", "data/profiles"):
        (_PROJECT_ROOT / d).mkdir(exist_ok=True, parents=True)


def load_config() -> dict:
    """
    Loads the main application configuration from data/config.json.
    Merges saved values with DEFAULTS to ensure all keys are present.
    """
    _ensure_dirs()
    if not CONFIG_PATH.exists() or CONFIG_PATH.stat().st_size == 0:
        save_config(DEFAULTS)
        return dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        data = {}
    return {**DEFAULTS, **data}


def save_config(cfg: dict):
    """
    Persists the provided configuration dictionary to data/config.json.
    Large runtime lists (like proxies) are excluded to keep the file lean.
    """
    _ensure_dirs()
    # Filter out transient runtime data
    clean = {k: v for k, v in cfg.items() if k not in ("proxies")}
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(clean, f, indent=4)


# ── Profile Management (Named Settings) ──────────────────────────────────────

def list_profiles() -> list[str]:
    """Returns a list of saved profile names from the profiles directory."""
    _ensure_dirs()
    pdir = _PROJECT_ROOT / "data" / "profiles"
    return [p.stem for p in pdir.glob("*.json")]


def save_profile(name: str, cfg: dict):
    """
    Saves the current configuration as a named profile for future recall.
    Excludes large runtime data (proxies) for storage efficiency.
    """
    _ensure_dirs()
    clean_name = "".join(c for c in name if c.isalnum() or c in ("-", "_")).strip()
    if not clean_name: 
        return
    
    path = _PROJECT_ROOT / "data" / "profiles" / f"{clean_name}.json"
    profile_data = {k: v for k, v in cfg.items() if k not in ("proxies")}
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(profile_data, f, indent=4)


def load_profile(name: str) -> dict | None:
    """Loads a named profile and merges it with application DEFAULTS."""
    path = _PROJECT_ROOT / "data" / "profiles" / f"{name}.json"
    if not path.exists(): 
        return None
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {**DEFAULTS, **data}
    except Exception:
        return None


# ── Secret & Path Resolvers ──────────────────────────────────────────────────

def get_webhook_url() -> str | None:
    """
    Resolves the Discord Webhook URL.
    Priority: 1. Environment Variable (.env) | 2. configuration file.
    """
    url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if url:
        return url
    cfg = load_config()
    return cfg.get("webhook") or None


def get_api_key() -> str:
    """Retrieves the API secret key used for GUI <-> Server authentication."""
    return os.getenv("API_SECRET_KEY", "dev-key-change-me")


def get_project_root() -> Path:
    """Returns the absolute Path to the project root directory."""
    return _PROJECT_ROOT


def get_proxies_path() -> Path:
    """Returns the Path to the proxy list file."""
    return _PROJECT_ROOT / "data" / "proxies.txt"


def get_names_path() -> Path:
    """Returns the Path to the username wordlist file."""
    return _PROJECT_ROOT / "data" / "names_to_check.txt"


def get_hits_path() -> Path:
    """Returns the Path to the successful hits file."""
    return _PROJECT_ROOT / "results" / "hits.txt"


def get_log_path() -> Path:
    """Returns the Path to the main application log file."""
    return _PROJECT_ROOT / "logs" / "log.txt"
