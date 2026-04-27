"""Cloud Checker by Cloudzik1337 DC: byid"""

import itertools
import string
import queue as queue_module
import threading
from time import sleep, time
from datetime import datetime
import traceback
import random
import os
from signal import signal, SIGINT
import requests
import json
from pathlib import Path
from urllib3.exceptions import MaxRetryError

VERSION = "1.0.6"

# ─────────────────────────────────────────────────────────────────────────────
#  Graceful exit on Ctrl+C
# ─────────────────────────────────────────────────────────────────────────────
def handler(signal_received, frame):
    print('\nSIGINT or CTRL-C detected. Exiting gracefully')
    exit(0)

signal(SIGINT, handler)

# ─────────────────────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────────────────────
confirmators = ["y", "yes", "1", "true", "t"]
negators     = ["n", "no",  "0", "false", "f"]

os.makedirs("logs",    exist_ok=True)
os.makedirs("results", exist_ok=True)
os.makedirs("data",    exist_ok=True)


def create_empty_file(file_path: str):
    p = Path(file_path)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8"):
            pass


def clear_file(file_path: str):
    p = Path(file_path)
    if p.exists():
        with p.open("w", encoding="utf-8"):
            pass


create_empty_file("logs/log.txt")
clear_file("logs/log.txt")
create_empty_file("results/hits.txt")
create_empty_file("data/names_to_check.txt")
create_empty_file("logs/error.txt")
clear_file("logs/error.txt")
create_empty_file("data/proxies.txt")

# ─────────────────────────────────────────────────────────────────────────────
#  Config  (cached – reads file only once per call group)
# ─────────────────────────────────────────────────────────────────────────────
class Config:
    """Cached JSON config reader/writer."""

    _CONFIG_PATH = "data/config.json"
    _cache: dict = {}

    def __init__(self):
        if not Path(self._CONFIG_PATH).exists() or os.path.getsize(self._CONFIG_PATH) == 0:
            with open(self._CONFIG_PATH, "w") as f:
                f.write("{}")
        self._load()

    def _load(self):
        with open(self._CONFIG_PATH, "r") as f:
            self._cache = json.load(f)

    def _save(self):
        with open(self._CONFIG_PATH, "w") as f:
            json.dump(self._cache, f, indent=4)

    def get(self, key):
        return self._cache.get(key)

    def set(self, key, value):
        self._cache[key] = value
        self._save()

    def get_all(self):
        return dict(self._cache)

# ─────────────────────────────────────────────────────────────────────────────
#  Logger  (with timestamps)
# ─────────────────────────────────────────────────────────────────────────────
class Logger:
    """File logger with timestamps."""

    def __init__(self, file_name: str):
        self.file_name = file_name
        self._file = open(file_name, "a", encoding="utf-8")
        self._lock = threading.Lock()

    def log(self, message: str):
        ts = datetime.now().strftime("%H:%M:%S")
        with self._lock:
            self._file.write(f"[{ts}] {message}\n")
            self._file.flush()

    def close(self):
        self._file.close()

# ─────────────────────────────────────────────────────────────────────────────
#  Colors
# ─────────────────────────────────────────────────────────────────────────────
class _Colors:
    """ANSI color helpers."""

    @staticmethod
    def _c(code): return f"\033[{code}m"

    ENDC      = _c.__func__(0)
    BOLD      = _c.__func__(1)
    RED       = _c.__func__(31)
    GREEN     = _c.__func__(32)
    YELLOW    = _c.__func__(33)
    CYAN      = _c.__func__(36)
    MAGENTA   = _c.__func__(35)
    GREY      = _c.__func__(90)

Colors = _Colors()

# ─────────────────────────────────────────────────────────────────────────────
#  Globals
# ─────────────────────────────────────────────────────────────────────────────
config = Config()
lock   = threading.Lock()
logger = Logger("logs/log.txt")
logger.log(f"CloudChecker v{VERSION} started")

DEACTIVATE_EVENT = threading.Event()   # thread-safe stop signal

# counters – always increment inside `lock`
RPS      = 0
REQUESTS = 0
WORKS    = 0
TAKEN    = 0

# ─────────────────────────────────────────────────────────────────────────────
#  Proxy loading
# ─────────────────────────────────────────────────────────────────────────────
with Path("data/proxies.txt").open("r", encoding="utf-8") as _pf:
    proxies = [l for l in _pf.read().splitlines() if l.strip()]

if not proxies:
    proxies = [None]

proxy_cycle = itertools.cycle(proxies)


def format_proxy(raw: str | None) -> str | None:
    """Convert IP:PORT:USER:PASS → http://USER:PASS@IP:PORT.  Handles existing formats."""
    if raw is None:
        return None
    raw = raw.strip()
    if not raw:
        return None
    if "@" not in raw:
        parts = raw.split(":")
        if len(parts) == 4:
            raw = f"{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
    return f"http://{raw}"


def clear():
    os.system("cls" if os.name == "nt" else "clear")

clear()

# ─────────────────────────────────────────────────────────────────────────────
#  ASCII banner
# ─────────────────────────────────────────────────────────────────────────────
g = Colors.GREY
r = Colors.RED
x = Colors.ENDC
ASCII = f"""
{g}                      :::!~!!!!!:.
                .xUHWH!! !!?M88WHX:.
                .X*#M@$!!  !X!M$$$$$$WWx:.
            :!!!!!!?H! :!$!$$$$$$$$$$8X:
            !!~  ~:~!! :~!$!#$$$$$$$$$$8X:
            :!~::!H!<   ~.U$X!?R$$$$$$$$MM!
            ~!~!!!!~~ .:XW$$$U!!?$$$$$$RMM!
            !:~~~ .:!M\"T#$$$$WX??#MRRMMM!
            ~?WuxiW*`   `\"#$$$$8!!!!??!!!
            :X- M$$$$       `\"T#$T~!8$WUXU~
            :%`  ~#$$$m:        ~!~ ?$$$$$$
        :!`.-   ~T$$$$8xx.  .xWW- ~\"\"##*\"
.....   -~~:< !    ~?T#$$@@W@*?$$      /`
W$@@M!!! .!~~ !!     .:XUW$W!~ `\"~:    :
#\"~~`.:x%`!!  !H:   !WM$$$$Ti.: .!WUn+!`
:::~:!!`:X~ .: ?H.!u \"$$$B$$$!W:U!T$$M~
.~~   :X@!.-~   ?@WTWo(\"*$$$W$TH$! `
Wi.~!X$?!-~    : ?$$$B$Wu(\"**$RM!
$R@i.~~ !     :   ~$$$$$B$$en:``
?MXT@Wx.~    :     ~\"##*$$$$M~

                    {r}@{x}  Cloud 2023                  {r}@{x}
                    {r}@{x}  github.com/cloudzik1337     {r}@{x}
                    {r}@{x}  discord.cloudzik.me         {r}@{x}
                    {r}@{x}  Version: {VERSION}              {r}@{x}
        """
clear()
print(ASCII)

# ─────────────────────────────────────────────────────────────────────────────
#  Pomelo – username checker
# ─────────────────────────────────────────────────────────────────────────────
class Pomelo:
    """Checks Discord username availability (tokenless)."""

    ENDPOINT = "https://discord.com/api/v9/unique-username/username-attempt-unauthed"

    def __init__(self):
        self.session            = requests.Session()
        self.proxies_not_working: list = []
        self.remove_proxies     = config.get("remove_proxies") or False
        self.timeout            = config.get("timeout") or 30
        logger.log(f"Pomelo init – timeout={self.timeout} remove_proxies={self.remove_proxies}")

    # ── proxy helpers ──────────────────────────────────────────────────
    def _next_proxy(self) -> str | None:
        """Return the next working proxy (formatted), or None for proxyless."""
        proxy = next(proxy_cycle)
        if self.remove_proxies:
            while proxy in self.proxies_not_working:
                proxy = next(proxy_cycle)
        return proxy

    def _mark_proxy_bad(self, proxy: str | None):
        if proxy and self.remove_proxies and proxy not in self.proxies_not_working:
            logger.log(f"Marking bad proxy: {proxy}")
            self.proxies_not_working.append(proxy)

    def _all_proxies_dead(self) -> bool:
        return self.remove_proxies and len(self.proxies_not_working) >= len(proxies)

    # ── main check (iterative, no recursion) ──────────────────────────
    def check(self, name_proxy: list) -> list:
        """Returns [available: bool, resp: dict, status: int] or [None, None, None] on stop."""
        global REQUESTS, WORKS, TAKEN

        # unpack initial context
        username, raw_proxy = name_proxy if len(name_proxy) == 2 else (name_proxy[0], self._next_proxy())

        while not DEACTIVATE_EVENT.is_set():
            proxy_url = format_proxy(raw_proxy)

            try:
                r = self.session.post(
                    url=self.ENDPOINT,
                    headers={"Content-Type": "application/json"},
                    json={"username": username},
                    proxies={"http": proxy_url, "https": proxy_url},
                    timeout=self.timeout,
                )

                with lock:
                    REQUESTS += 1

                # ── 2xx ───────────────────────────────────────────────
                if r.status_code in (200, 201, 204):
                    try:
                        resp_json = r.json()
                    except Exception:
                        resp_json = {}
                    if not resp_json:
                        logger.log(f"Empty/non-JSON response for {username}")
                        sleep(0.5)
                        continue   # retry

                    if resp_json.get("taken"):
                        with lock:
                            TAKEN += 1
                        return [False, resp_json, r.status_code]
                    else:
                        with lock:
                            WORKS += 1
                        return [True, resp_json, r.status_code]

                # ── 429 rate-limit ─────────────────────────────────────
                elif r.status_code == 429:
                    try:
                        retry_after = r.json().get("retry_after", 5)
                    except Exception:
                        retry_after = 5
                    retry_after = min(float(retry_after), 30)
                    if proxy_url is None:
                        print(f"[{Colors.YELLOW}!{Colors.ENDC}] PROXYLESS RATELIMITED – sleeping {retry_after}s")
                        sleep(retry_after)
                    else:
                        # with a proxy: mark it bad and rotate
                        logger.log(f"429 on proxy {proxy_url} – rotating")
                        self._mark_proxy_bad(raw_proxy)
                        raw_proxy = self._next_proxy()
                        if self._all_proxies_dead():
                            print(f"\n{Colors.RED}All proxies dead!{Colors.ENDC}")
                            DEACTIVATE_EVENT.set()
                            break

                # ── other HTTP errors ──────────────────────────────────
                else:
                    logger.log(f"HTTP {r.status_code} for {username}: {r.text[:200]}")
                    sleep(1)

            # ── network errors: rotate proxy ───────────────────────────
            except (requests.exceptions.ProxyError,
                    requests.exceptions.ConnectionError,
                    requests.exceptions.ReadTimeout,
                    MaxRetryError) as e:
                logger.log(f"Network error ({type(e).__name__}) proxy={proxy_url}")
                self._mark_proxy_bad(raw_proxy)
                raw_proxy = self._next_proxy()
                if self._all_proxies_dead():
                    print(f"\n{Colors.RED}All proxies dead!{Colors.ENDC}")
                    DEACTIVATE_EVENT.set()
                    break

            # ── unknown error ──────────────────────────────────────────
            except Exception:
                exc = traceback.format_exc()
                logger.log(f"Unexpected error: {exc[:300]}")
                with open("logs/error.txt", "a", encoding="utf-8") as ef:   # append, not overwrite
                    ef.write(f"[{datetime.now()}] {exc}\n")
                sleep(0.5)

        return [None, None, None]


# ─────────────────────────────────────────────────────────────────────────────
#  First-run setup flow
# ─────────────────────────────────────────────────────────────────────────────
CHARS    = string.ascii_lowercase + string.digits + "_."
combos: list[str] = []

with open("data/names_to_check.txt", "r", encoding="utf-8") as f:
    combos = f.read().splitlines()

config_str = json.dumps(config.get_all())

if config_str in ("{}", "") or config.get("remove_proxies") is None:
    # webhook
    if config.get("webhook") is None:
        if input(f"Send hits to webhook? [y/n] {Colors.YELLOW}>>>{Colors.ENDC} ").lower() in confirmators:
            wh = input(f"Webhook URL {Colors.YELLOW}>>>{Colors.ENDC} ")
            config.set("webhook", wh)
            print(f"{Colors.MAGENTA}Use <name>, <time>, <elapsed>, <RPS> in message.{Colors.ENDC}")
            msg = input(f"Message template {Colors.YELLOW}>>>{Colors.ENDC} ")
            config.set("message", msg)
        else:
            config.set("webhook", None)

    # proxy setup
    if config.get("remove_proxies") is None:
        t_raw = input(f"Timeout in seconds (default 30) {Colors.YELLOW}>>>{Colors.ENDC} ").strip()
        config.set("timeout", int(t_raw) if t_raw.isdigit() else 30)

        if input(f"Use proxies? [y/n] {Colors.YELLOW}>>>{Colors.ENDC} ").lower() in confirmators:
            if input(f"Rotating proxies (login:pass@host:port)? [y/n] {Colors.YELLOW}>>>{Colors.ENDC} ").lower() in confirmators:
                proxy_file = input(f"Path to proxy file {Colors.YELLOW}>>>{Colors.ENDC} ").strip()
                with open(proxy_file, "r", encoding="utf-8") as pf:
                    proxies[:] = [l for l in pf.read().splitlines() if l.strip()]
                config.set("remove_proxies", False)
            else:
                print("Add proxies to data/proxies.txt and press Enter.")
                input()
                with open("data/proxies.txt", "r", encoding="utf-8") as pf:
                    loaded = [l for l in pf.read().splitlines() if l.strip()]
                if loaded:
                    proxies[:] = loaded
                    print(f"{Colors.MAGENTA}Loaded {len(proxies)} proxies.{Colors.ENDC}")
                else:
                    proxies[:] = [None]
                    print(f"{Colors.RED}No proxies – switching to proxyless.{Colors.ENDC}")
                proxy_cycle = itertools.cycle(proxies)
                remove = input(f"Remove bad proxies automatically? [y/n] {Colors.YELLOW}>>>{Colors.ENDC} ")
                config.set("remove_proxies", remove.lower() in confirmators)
        else:
            print(f"{Colors.YELLOW}Proxyless mode – recommend closing Discord client.{Colors.ENDC}")
            config.set("remove_proxies", False)
            input("Press Enter to continue…")
else:
    logger.log(f"Config loaded: {config.get_all()}")

# ─────────────────────────────────────────────────────────────────────────────
#  Queue loading
# ─────────────────────────────────────────────────────────────────────────────
if not combos:
    length = int(input(f"Username length {Colors.YELLOW}>>>{Colors.ENDC} "))
    with open("data/names_to_check.txt", "w", encoding="utf-8") as f:
        for combo in itertools.product(CHARS, repeat=length):
            f.write("".join(combo) + "\n")
    with open("data/names_to_check.txt", "r", encoding="utf-8") as f:
        combos = f.read().splitlines()

logger.log(f"Loaded {len(combos)} combos")
longest_name = max(len(n) for n in combos)

check_queue: queue_module.Queue = queue_module.Queue()

try:
    combos = random.sample(combos, 50_000)
except ValueError:
    pass

for n in combos:
    print(f"[{Colors.YELLOW}+{Colors.ENDC}] Queuing: {Colors.CYAN}{n}{Colors.ENDC}", end="\r")
    check_queue.put([n.strip(), next(proxy_cycle)])

CLOUDCHECKER = Pomelo()
logger.log("Pomelo checker initialised")

# ─────────────────────────────────────────────────────────────────────────────
#  Worker thread
# ─────────────────────────────────────────────────────────────────────────────
def worker(worker_id: int):
    logger.log(f"Worker {worker_id} started")
    print(f"[{Colors.CYAN}Worker {worker_id}{Colors.ENDC}] Started")

    while not check_queue.empty() and not DEACTIVATE_EVENT.is_set():
        item = check_queue.get()
        username = item[0]
        print(f"[{Colors.CYAN}W{worker_id}{Colors.ENDC}] Checking: {Colors.YELLOW}{username}{Colors.ENDC}", end="\r")

        try:
            result = CLOUDCHECKER.check(item)
        except Exception:
            exc = traceback.format_exc()
            with lock:
                with open("logs/error.txt", "a", encoding="utf-8") as ef:
                    ef.write(f"[{datetime.now()}] worker {worker_id}: {exc}\n")
            check_queue.task_done()
            continue

        available, resp_json, status_code = result if result else (None, None, None)

        proxy_raw = item[1] if len(item) > 1 else None
        proxy_display = (str(proxy_raw)[:12] + "***") if proxy_raw else "Proxyless"

        with lock:
            pad = " " * max(0, longest_name - len(username))
            if available is True:
                print(f"[{Colors.GREEN}+{Colors.ENDC}] Available : {Colors.CYAN}{username}{Colors.ENDC}{pad}  RPS: {Colors.CYAN}{RPS}/s{Colors.ENDC}  proxy: {Colors.CYAN}{proxy_display}{Colors.ENDC}")
                with open("results/hits.txt", "a", encoding="utf-8") as hf:
                    hf.write(username + "\n")

            elif available is False:
                print(f"[{Colors.RED}-{Colors.ENDC}]   Taken   : {Colors.CYAN}{username}{Colors.ENDC}{pad}  RPS: {Colors.CYAN}{RPS}/s{Colors.ENDC}  proxy: {Colors.CYAN}{proxy_display}{Colors.ENDC}")

            elif available is None:
                pass  # deactivated – silently discard

            else:
                with open("logs/error.txt", "a", encoding="utf-8") as ef:
                    ef.write(f"[{datetime.now()}] {username}: available={available} resp={resp_json}\n")

        check_queue.task_done()

# ─────────────────────────────────────────────────────────────────────────────
#  RPS calculator
# ─────────────────────────────────────────────────────────────────────────────
def rps_calculator():
    global RPS
    while not DEACTIVATE_EVENT.is_set():
        before = REQUESTS
        sleep(1)
        with lock:
            RPS = REQUESTS - before

start_time = time()
threading.Thread(target=rps_calculator, daemon=True).start()

# ─────────────────────────────────────────────────────────────────────────────
#  Title spinner (Windows only)
# ─────────────────────────────────────────────────────────────────────────────
def title_spinner():
    titles = ["CloudChecker", "Available:{WORKS}", "Taken:{TAKEN}", "Req:{REQUESTS}", "RPS:{RPS}", "Elapsed:{ELAPSED}s"]
    while not DEACTIVATE_EVENT.is_set():
        for t in titles:
            rendered = t.format(WORKS=WORKS, TAKEN=TAKEN, REQUESTS=REQUESTS, RPS=RPS,
                                ELAPSED=round(time() - start_time))
            os.system(f"title {rendered}")
            sleep(0.5)

if os.name == "nt":
    threading.Thread(target=title_spinner, daemon=True).start()

# ─────────────────────────────────────────────────────────────────────────────
#  Webhook processor
# ─────────────────────────────────────────────────────────────────────────────
def webhook_processor():
    logger.log("Webhook processor started")
    webhook = config.get("webhook")
    message = config.get("message") or "<name>"
    _proc_start = time()
    known_hits: set = set()

    # seed with existing hits so we don't re-send on restart
    try:
        with open("results/hits.txt", "r", encoding="utf-8") as f:
            known_hits = set(f.read().splitlines())
    except Exception:
        pass

    while not DEACTIVATE_EVENT.is_set():
        try:
            sleep(1)
            with open("results/hits.txt", "r", encoding="utf-8") as f:
                current = set(f.read().splitlines())
            new_hits = current - known_hits
            if not new_hits:
                continue
            known_hits = current

            elapsed = round(time() - _proc_start)
            payload_lines = []
            for name in new_hits:
                ts = f"<t:{round(time())}:T>"
                line = message.replace("<name>", name).replace("<time>", ts) \
                               .replace("<elapsed>", str(elapsed)).replace("<RPS>", str(RPS))
                payload_lines.append(line)

            resp = CLOUDCHECKER.session.post(
                url=webhook,
                json={
                    "content": "\n".join(payload_lines),
                    "username": "CloudChecker",
                    "avatar_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/9/95/Burning_Yellow_Sunset.jpg/1280px-Burning_Yellow_Sunset.jpg",
                },
                timeout=10,
            )
            if resp.status_code == 429:
                sleep(resp.json().get("retry_after", 5))

        except Exception:
            logger.log(f"Webhook error: {traceback.format_exc()[:200]}")

if config.get("webhook"):
    threading.Thread(target=webhook_processor, daemon=True).start()

# ─────────────────────────────────────────────────────────────────────────────
#  Start threads
# ─────────────────────────────────────────────────────────────────────────────
clear()
print(ASCII)
print(f"[{Colors.YELLOW}+{Colors.ENDC}] Loaded {Colors.CYAN}{check_queue.qsize()}{Colors.ENDC} usernames into queue")

n_threads = int(input(f"How many threads? {Colors.YELLOW}>>>{Colors.ENDC} "))

for countdown in range(5, 0, -1):
    print(f"Starting in {countdown}s with {n_threads} threads (Ctrl+C to abort)", end="\r")
    sleep(1)
print(f"Starting now!  {n_threads} threads running…                            ")

threads = []
for i in range(n_threads):
    t = threading.Thread(target=worker, args=(i,))
    t.daemon = True
    t.start()
    threads.append(t)

logger.log(f"Started {n_threads} threads")
check_queue.join()

# ─────────────────────────────────────────────────────────────────────────────
#  Summary
# ─────────────────────────────────────────────────────────────────────────────
elapsed_total = round(time() - start_time)
print(f"\n[{Colors.GREEN}+{Colors.ENDC}] Done!")
print(f"[{Colors.GREEN}+{Colors.ENDC}] Total requests : {Colors.CYAN}{REQUESTS}{Colors.ENDC}")
print(f"[{Colors.GREEN}+{Colors.ENDC}] Available names: {Colors.CYAN}{WORKS}{Colors.ENDC}")
print(f"[{Colors.GREEN}+{Colors.ENDC}] Taken names    : {Colors.CYAN}{TAKEN}{Colors.ENDC}")
print(f"[{Colors.GREEN}+{Colors.ENDC}] Elapsed time   : {Colors.CYAN}{elapsed_total}s{Colors.ENDC}")
logger.log(f"Finished. requests={REQUESTS} works={WORKS} taken={TAKEN} elapsed={elapsed_total}s")
logger.close()
