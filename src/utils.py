"""
CloudChecker Pro — Shared Utilities
Contains helper functions for data transformation and string normalization.
"""

def format_proxy(raw: str | None) -> str | None:
    """
    Normalizes a proxy string into a standard HTTP URL format.
    Supports:
    - IP:PORT:USER:PASS (Legacy format)
    - USER:PASS@IP:PORT (Modern format)
    - IP:PORT (No-auth format)
    
    Returns: A string prefixed with 'http://' or None if invalid.
    """
    if not raw:
        return None
    raw = raw.strip()
    if not raw:
        return None

    # Handle IP:PORT:USER:PASS → USER:PASS@IP:PORT transformation
    if "@" not in raw:
        parts = raw.split(":")
        if len(parts) == 4:
            raw = f"{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
            
    # Ensure protocols are present for aiohttp compatibility
    if not raw.startswith("http"):
        raw = f"http://{raw}"
    return raw
