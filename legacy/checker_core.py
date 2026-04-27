import asyncio
import aiohttp
import itertools
import string
import random
from pathlib import Path

ENDPOINT = "https://discord.com/api/v9/unique-username/username-attempt-unauthed"

# Modern browser User-Agents
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edge/122.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Android 14; Mobile; rv:122.0) Gecko/122.0 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 OPR/107.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Vivaldi/6.5.3206.63",
    "Mozilla/5.0 (X11; Fedora; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.2365.66"
]

def format_proxy(raw: str | None) -> str | None:
    if not raw: return None
    raw = raw.strip()
    if "@" not in raw:
        parts = raw.split(":")
        if len(parts) == 4: raw = f"{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
    return f"http://{raw}"

class AsyncChecker:
    def __init__(self, proxies: list, timeout: int, remove_proxies: bool,
                 rate_limit_delay: float = 0.1, max_concurrent: int = 50):
        self.proxies = proxies if (proxies and proxies[0]) else [None]
        self.proxy_cycle = itertools.cycle(self.proxies)
        self.proxies_bad = set()
        self.timeout = timeout
        self.remove_proxies = remove_proxies
        self.rate_limit_delay = rate_limit_delay
        self.requests = 0
        self.works = 0
        self.taken = 0
        self.rps = 0
        self.last_name = ""
        self.p_tested_count = 0
        self.history = []  # List of dicts: {"user": str, "status": str, "ts": str}
        self.stop_event = asyncio.Event()
        self._sem = asyncio.Semaphore(max_concurrent)
        self.global_backoff_until = 0.0 # Time.time() + seconds

    async def test_proxies(self, session: aiohttp.ClientSession):
        """Pre-scan health check. Sets proxies_bad for dead ones."""
        if not self.proxies or not self.proxies[0]: return
        unique = list(set(self.proxies))
        self.p_tested_count = 0
        print(f"[Core] Testing {len(unique)} unique proxies...")
        async def _test(p):
            p_url = format_proxy(p)
            try:
                async with session.get("https://discord.com/api/v9/gateway", 
                                       proxy=p_url, 
                                       timeout=aiohttp.ClientTimeout(total=5)) as r:
                    if r.status not in (200, 429):
                        self.proxies_bad.add(p)
            except:
                self.proxies_bad.add(p)
            finally:
                self.p_tested_count += 1
        tasks = [_test(p) for p in unique]
        await asyncio.gather(*tasks)
        print(f"[Core] Health check done. Bad proxies: {len(self.proxies_bad)}")

    def _next_proxy(self):
        p = next(self.proxy_cycle)
        if self.remove_proxies and len(self.proxies_bad) < len(self.proxies):
            tried = 0
            while p in self.proxies_bad and tried < len(self.proxies):
                p = next(self.proxy_cycle)
                tried += 1
        return p

    async def check_one(self, session: aiohttp.ClientSession, username: str, proxy: str | None):
        if self.stop_event.is_set(): return None, None
        current_proxy = proxy
        from datetime import datetime
        import time
        max_retries = 10 # More retries before re-queueing
        attempts = 0
        
        while attempts < max_retries and not self.stop_event.is_set():
            # ❄️ GLOBAL BACKOFF CHECK
            now = time.time()
            if now < self.global_backoff_until:
                wait_time = self.global_backoff_until - now
                if wait_time > 0.1:
                    await asyncio.sleep(min(wait_time, 2.0))
                    continue

            ts_now = datetime.now().strftime("%H:%M:%S")
            p_url = format_proxy(current_proxy)

            try:
                async with self._sem:
                    if self.rate_limit_delay > 0:
                        await asyncio.sleep(self.rate_limit_delay)
                    
                    headers = {
                        "Content-Type": "application/json",
                        "User-Agent": random.choice(USER_AGENTS),
                        "Accept": "*/*",
                        "Origin": "https://discord.com",
                        "Referer": "https://discord.com/"
                    }
                    
                    async with session.post(
                        ENDPOINT,
                        json={"username": username},
                        proxy=p_url,
                        timeout=aiohttp.ClientTimeout(total=self.timeout),
                        headers=headers
                    ) as r:
                        self.requests += 1
                        self.last_name = username

                        if r.status in (200, 201, 204):
                            try: resp = await r.json()
                            except: resp = {}
                            is_taken = resp.get("taken")
                            st = "Taken" if is_taken else "Available"
                            self.history.insert(0, {"user": username, "status": st, "ts": ts_now})
                            self.history = self.history[:50]

                            if is_taken is True:
                                self.taken += 1; return False, resp
                            elif is_taken is False:
                                self.works += 1; return True, resp
                            else:
                                await asyncio.sleep(0.5)
                                current_proxy = self._next_proxy()
                                continue

                        elif r.status == 429:
                            try: d = await r.json()
                            except: d = {}
                            wait = min(float(d.get("retry_after", 3)), 60)
                            # ❄️ SET GLOBAL BACKOFF
                            self.global_backoff_until = time.time() + wait
                            
                            self.history.insert(0, {"user": username, "status": f"Wait {int(wait)}s", "ts": ts_now})
                            self.history = self.history[:50]
                            
                            await asyncio.sleep(wait)
                            current_proxy = self._next_proxy()
                            continue

                        elif r.status in (403, 401):
                            self.history.insert(0, {"user": username, "status": "Blocked", "ts": ts_now})
                            self.history = self.history[:50]
                            # Likely Proxy Ban
                            if self.remove_proxies and current_proxy:
                                self.proxies_bad.add(current_proxy)
                            current_proxy = self._next_proxy()
                            await asyncio.sleep(0.5)
                            attempts += 1; continue
                        elif r.status == 400:
                            self.history.insert(0, {"user": username, "status": "Invalid", "ts": ts_now})
                            self.history = self.history[:50]
                            return None, {"err": "400"}
                        else:
                            self.history.insert(0, {"user": username, "status": f"HTTP:{r.status}", "ts": ts_now})
                            self.history = self.history[:50]
                            current_proxy = self._next_proxy()
                            attempts += 1; await asyncio.sleep(0.5); continue

            except (asyncio.TimeoutError, aiohttp.ClientError):
                self.history.insert(0, {"user": username, "status": "Timeout/Slow", "ts": datetime.now().strftime("%H:%M:%S")})
                self.history = self.history[:50]
                # Rotate immediately on timeout, don't mark as bad unless it happens a lot
                # because it might just be the global congestion
                current_proxy = self._next_proxy()
                attempts += 1; await asyncio.sleep(0.2)
            except Exception:
                self.history.insert(0, {"user": username, "status": "Err", "ts": datetime.now().strftime("%H:%M:%S")})
                self.history = self.history[:50]
                current_proxy = self._next_proxy()
                attempts += 1; await asyncio.sleep(0.1)

        return None, None

    async def rps_loop(self):
        while not self.stop_event.is_set():
            before = self.requests
            await asyncio.sleep(1)
            self.rps = self.requests - before

def generate_combos(length: int):
    chars = string.ascii_lowercase + string.digits + "_."
    return ["".join(c) for c in itertools.product(chars, repeat=length)]
