"""
CloudChecker Pro — Logging Subsystem
Provides a thread-safe, dual-handler logger (File + Console) to trace application behavior.
"""

import logging
from pathlib import Path

from src.config import get_log_path, get_project_root


def setup_logger(name: str = "cloudchecker") -> logging.Logger:
    """
    Configures and returns a centralized logger instance.
    - File Handler: DEBUG level, persists to logs/log.txt.
    - Console Handler: INFO level, provides real-time feedback.
    """
    log_path = get_log_path()
    log_path.parent.mkdir(exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # Prevent duplicate handlers on re-import

    logger.setLevel(logging.DEBUG)
    
    # Standard format: [Time] Level — Message
    fmt = logging.Formatter("[%(asctime)s] %(levelname)s — %(message)s", datefmt="%H:%M:%S")

    # 1. File Handler (Deep Trace)
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    # 2. Console Handler (User Feedback)
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    return logger


# Global logger instance for easy import across the project
log = setup_logger()
