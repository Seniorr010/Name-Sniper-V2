"""
Async checker engine — the heart of CloudChecker Pro.
Fixes vs old checker_core.py:
  - collections.deque(maxlen=50) for history (no repeated slicing)
  - All imports at top level
  - Semaphore-limited proxy health check
  - Specific exception handling (no bare except)
"""

import asyncio
import itertools
import random
import time
from collections import deque
from datetime import datetime

import aiohttp

from src.utils import format_proxy

ENDPOINT = "https://discord.com/api/v9/unique-username/username-attempt-unauthed"

# Modern browser User-Agents (rotated per-request for fingerprint diversity)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/111.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",

    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",

    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:119.0) Gecko/20100101 Firefox/119.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:115.0) Gecko/20100101 Firefox/115.0",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",

    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.4; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.3; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7; rv:124.0) Gecko/20100101 Firefox/124.0",

    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Safari/605.1.15",

    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.2365.66",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.2277.128",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.2210.144",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",

    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 OPR/108.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 OPR/107.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 OPR/106.0.0.0",

    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_3_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Mobile/15E148 Safari/604.1",

    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 11; SM-A525F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",

    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Vivaldi/6.6.3271.45",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Vivaldi/6.5.3206.63",
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Linux; Android 11; SM-G981B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36 Edg/113.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64; rv:143.0) Gecko/20100101 Firefox/143.0",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 Edg/128.0.0.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:118.0) Gecko/20100101 Firefox/118.0",
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 11; SM-G981B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36 Edg/135.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:132.0) Gecko/20100101 Firefox/132.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:134.0) Gecko/20100101 Firefox/134.0",
    "Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36 Edg/117.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36",
]



class ProxyStats:
    """Tracks the real-time health and performance metrics of a single proxy."""
    def __init__(self, addr: str):
        self.addr = addr
        self.success = 0
        self.fail = 0
        self.rate_limit = 0
        self.jailed_until = 0.0  # Timestamp when the proxy can be used again
        self.is_dead = False     # Set to True if the proxy fails connectivity tests
        self.latency = 0.0       # Round-trip time in seconds

    @property
    def status(self) -> str:
        """Returns the current operational status of the proxy."""
        if self.is_dead: return "dead"
        if self.is_jailed: return "jailed"
        return "active"

    @property
    def is_jailed(self) -> bool:
        """Checks if the proxy is currently under a rate-limit cooldown."""
        return time.time() < self.jailed_until

class ProxyManager:
    """Manages a pool of proxies with intelligent rotation and health tracking."""
    def __init__(self, proxies: list[str], remove_bad: bool = True):
        self.proxies = [ProxyStats(p) for p in (proxies if (proxies and proxies[0]) else [None])]
        self.remove_bad = remove_bad
        self._idx = 0

    def get_proxy(self) -> str | None:
        """
        Retrieves the next optimal proxy using a Round-Robin algorithm.
        Priority: Active -> Jailed (if all are jailed) -> None (if all are dead).
        """
        if len(self.proxies) == 1 and self.proxies[0].addr is None:
            return None

        # Attempt to find the next valid, non-jailed proxy
        for _ in range(len(self.proxies)):
            self._idx = (self._idx + 1) % len(self.proxies)
            p = self.proxies[self._idx]
            if not p.is_dead and not p.is_jailed:
                return p.addr
        
        # Fallback: if all are jailed/dead, return the first one that isn't hard-dead
        for p in self.proxies:
            if not p.is_dead: return p.addr
        return None

    def report(self, addr: str | None, status: str, retry_after: float = 0, **kwargs):
        """Updates proxy statistics based on request outcomes."""
        if addr is None: return
        for p in self.proxies:
            if p.addr == addr:
                if status == "success": p.success += 1
                elif status == "fail": p.fail += 1
                elif status == "429":
                    p.rate_limit += 1
                    # Impose a minimum 5-minute 'jail' time or obey retry-after header
                    p.jailed_until = time.time() + max(retry_after, 300)
                elif status == "dead":
                    p.is_dead = True
                
                if "latency" in kwargs:
                    p.latency = kwargs["latency"]
                break

    def get_telemetry(self) -> dict:
        """Returns high-level health metrics for the entire proxy pool."""
        total = len(self.proxies)
        active = sum(1 for p in self.proxies if not p.is_dead and not p.is_jailed)
        jailed = sum(1 for p in self.proxies if p.is_jailed)
        dead = sum(1 for p in self.proxies if p.is_dead)
        return {"total": total, "active": active, "jailed": jailed, "dead": dead}


class AsyncChecker:
    """
    High-performance asynchronous scanning engine.
    Orchestrates distributed checks, proxy rotation, and automated claiming.
    """

    def __init__(self, proxies: list[str] = None, timeout: int = 10, remove_proxies: bool = True, 
                 rate_limit_delay: float = 0.1, max_concurrent: int = 10, webhook_url: str = None,
                 claim_tokens: list[str] = None, auto_claim: bool = False):
        self.pm = ProxyManager(proxies, remove_bad=remove_proxies)
        self.timeout = timeout
        self.rate_limit_delay = rate_limit_delay
        self.webhook_url = webhook_url
        self.claim_tokens = claim_tokens or []
        # Round-Robin iterator for multi-token claiming
        self._token_cycle = itertools.cycle(self.claim_tokens) if self.claim_tokens else None
        self.auto_claim = auto_claim

        # Session Metrics
        self.requests = 0
        self.works = 0
        self.taken = 0
        self.rps = 0
        self.last_name = ""
        self.p_tested_count = 0  # Counter for bulk proxy testing

        self.history: deque = deque(maxlen=50)  # Live feed of recent attempts
        self.stop_event = asyncio.Event()       # Signals the engine to shut down
        self._sem = asyncio.Semaphore(max_concurrent) # Throttles parallel requests
        self.global_backoff_until: float = 0.0  # Dynamic backoff for API-wide pressure

    async def test_proxies(self, session: aiohttp.ClientSession, max_parallel: int = 30):
        """Performs a bulk connectivity and latency check against all loaded proxies."""
        if not self.pm.proxies or self.pm.proxies[0].addr is None:
            return
        unique = [p.addr for p in self.pm.proxies]
        self.p_tested_count = 0
        sem = asyncio.Semaphore(max_parallel)

        async def _test(p: str):
            p_url = format_proxy(p)
            async with sem:
                start = time.perf_counter()
                try:
                    # Check connection to a stable Discord endpoint
                    async with session.get(
                        "https://discord.com/api/v9/gateway",
                        proxy=p_url,
                        timeout=aiohttp.ClientTimeout(total=5),
                    ) as r:
                        lat = time.perf_counter() - start
                        if r.status in (200, 429):
                            self.pm.report(p, "success", latency=lat)
                        else:
                            self.pm.report(p, "dead", latency=lat)
                except Exception:
                    # Mark proxy as dead if any connection error occurs
                    self.pm.report(p, "dead", latency=0)
                finally:
                    self.p_tested_count += 1

        await asyncio.gather(*[_test(p) for p in unique])

    async def check_one(
        self, session: aiohttp.ClientSession, username: str, proxy: str | None
    ) -> tuple[bool | None, dict | None]:
        """
        Handles the lifecycle of a single username check.
        Implements intelligent retries and dynamic failover between proxies.
        """
        if self.stop_event.is_set():
            return None, None

        current_proxy = proxy or self.pm.get_proxy()
        max_retries = 15
        attempts = 0

        while attempts < max_retries and not self.stop_event.is_set():
            now = time.time()
            # Apply global backoff if the API is under heavy rate-limiting
            if now < self.global_backoff_until:
                await asyncio.sleep(min(self.global_backoff_until - now, 2.0))
                continue

            ts_now = datetime.now().strftime("%H:%M:%S")
            p_url = format_proxy(current_proxy)

            try:
                async with self._sem:
                    # Enforce a minimum delay between requests if configured
                    if self.rate_limit_delay > 0:
                        await asyncio.sleep(self.rate_limit_delay)

                    ua = random.choice(USER_AGENTS)
                    headers = {
                        "Content-Type": "application/json",
                        "User-Agent": ua,
                        "Accept": "*/*",
                        "Origin": "https://discord.com",
                        "Referer": "https://discord.com/",
                    }

                    async with session.post(
                        ENDPOINT,
                        json={"username": username},
                        proxy=p_url,
                        timeout=aiohttp.ClientTimeout(total=self.timeout),
                        headers=headers,
                    ) as r:
                        self.requests += 1
                        self.last_name = username

                        if r.status in (200, 201, 204):
                            resp = await r.json() if r.content_type == 'application/json' else {}
                            is_taken = resp.get("taken")
                            st = "Taken" if is_taken else "Available"
                            
                            self.pm.report(current_proxy, "success")
                            self.history.appendleft({
                                "user": username, "status": st, "ts": ts_now,
                                "proxy": current_proxy or "Direct", "ua": ua
                            })

                            if is_taken is False:
                                self.works += 1
                                # Logic for Auto-Claimer and Notifications
                                if self.auto_claim and self.claim_tokens:
                                    await self._claim_username(username)
                                if self.webhook_url:
                                    await self.send_webhook_v2(username, current_proxy)
                                return True, resp
                            else:
                                self.taken += 1
                                return False, resp

                        elif r.status == 429:
                            # Handle Discord Rate Limits
                            d = await r.json() if r.content_type == 'application/json' else {}
                            wait = min(float(d.get("retry_after", 3)), 600)
                            
                            self.pm.report(current_proxy, "429", wait)
                            self.global_backoff_until = time.time() + min(wait, 5) # Light global backoff
                            
                            self.history.appendleft({
                                "user": username, "status": f"Jailed {int(wait)}s", "ts": ts_now,
                                "proxy": current_proxy or "Direct", "ua": ua
                            })
                            current_proxy = self.pm.get_proxy()
                            attempts += 1
                            continue

                        elif r.status in (403, 401):
                            # Proxy might be blocked or require different auth
                            self.pm.report(current_proxy, "dead")
                            current_proxy = self.pm.get_proxy()
                            attempts += 1
                            continue

                        else:
                            # Generic failure, try next proxy
                            self.pm.report(current_proxy, "fail")
                            current_proxy = self.pm.get_proxy()
                            attempts += 1
                            continue

            except Exception:
                # Catch-all for networking issues (timeouts, resets)
                self.pm.report(current_proxy, "fail")
                attempts += 1
                current_proxy = self.pm.get_proxy()
                await asyncio.sleep(0.5)

        return None, None

    async def send_webhook_v2(self, username: str, proxy: str | None):
        """Sends a rich Discord embed notification when a hit is found."""
        if not self.webhook_url: return
        
        # Calculate session telemetry
        if not hasattr(self, 'start_ts'): self.start_ts = time.time()
        elapsed = int(time.time() - self.start_ts)
        
        payload = {
            "embeds": [{
                "title": "💎 Discord Username Hit!",
                "color": 0x2ecc71, # Emerald Green
                "fields": [
                    {"name": "👤 Username", "value": f"`{username}`", "inline": True},
                    {"name": "🌐 Proxy", "value": f"`{proxy or 'Direct'}`", "inline": True},
                    {"name": "📊 Session Stats", "value": f"Hits: {self.works} | RPS: {self.rps} | Elapsed: {elapsed}s"},
                ],
                "footer": {"text": "CloudChecker Pro v3.5 | Modern Discord Sniper"},
                "timestamp": datetime.utcnow().isoformat()
            }]
        }
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(self.webhook_url, json=payload) as r:
                    pass
        except Exception:
            # Silently fail webhook sends to not interrupt main logic
            pass

    async def rps_loop(self):
        """Background loop to calculate real-time Requests Per Second (RPS)."""
        self.start_ts = time.time()
        while not self.stop_event.is_set():
            before = self.requests
            await asyncio.sleep(1)
            self.rps = self.requests - before

    async def _claim_username(self, username: str):
        """
        Attempts to secure the available username by PATCHing the user profile.
        Rotates through the provided Discord tokens using a Round-Robin strategy.
        """
        if not self._token_cycle: return
        token = next(self._token_cycle)
        
        url = "https://discord.com/api/v9/users/@me"
        headers = {
            "Authorization": token,
            "Content-Type": "application/json",
            "User-Agent": random.choice(USER_AGENTS)
        }
        payload = {"username": username}
        
        try:
            async with aiohttp.ClientSession() as s:
                async with s.patch(url, json=payload, headers=headers, timeout=10) as r:
                    # res = await r.json() if r.content_type == 'application/json' else await r.text() # Original line, commented out as `res` was unused
                    if r.status in (200, 204):
                        self.history.appendleft({
                            "user": username, "status": "CLAIMED! ✅", "ts": datetime.now().strftime("%H:%M:%S"),
                            "proxy": f"Token: {token[:6]}...", "ua": "System"
                        })
                    else:
                        self.history.appendleft({
                            "user": username, "status": f"Claim Fail ({r.status}) ❌", "ts": datetime.now().strftime("%H:%M:%S"),
                            "proxy": f"Token: {token[:6]}...", "ua": "System"
                        })
        except Exception:
            # Silently fail claim attempts to not interrupt main logic
            pass
