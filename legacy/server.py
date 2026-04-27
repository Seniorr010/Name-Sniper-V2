"""
CloudChecker Pro — Flask API Backend (server.py)
All checker logic lives here. GUI is just a client.
Run: python server.py
"""

import asyncio
import itertools
import json
import os
import random
import threading
from datetime import timedelta
from pathlib import Path
from time import time

import aiohttp
from flask import Flask, jsonify, request
from flask_cors import CORS

from checker_core import AsyncChecker, generate_combos

app = Flask(__name__)
CORS(app)

CONFIG_PATH = "data/config.json"

# ─── Global state ────────────────────────────────────────────────────────────
_engine: AsyncChecker | None = None
_scan_thread: threading.Thread | None = None
_start_ts = 0.0
_done = 0
_total = 0
_hits: list[str] = []
_status = "idle"   # idle | running | stopped | finished
_lock = threading.Lock()

# ─── Config helpers ───────────────────────────────────────────────────────────
def load_config() -> dict:
    Path("data").mkdir(exist_ok=True)
    if not Path(CONFIG_PATH).exists():
        with open(CONFIG_PATH, "w") as f: f.write("{}")
    with open(CONFIG_PATH) as f:
        try: return json.load(f)
        except: return {}

def save_config(cfg: dict):
    Path("data").mkdir(exist_ok=True)
    with open(CONFIG_PATH, "w") as f: json.dump(cfg, f, indent=4)

# ─── Endpoints ───────────────────────────────────────────────────────────────
@app.route("/status")
def status():
    global _engine, _done, _total, _start_ts, _hits, _status
    elapsed = int(time() - _start_ts) if _start_ts else 0
    rps = _engine.rps if _engine else 0
    works = _engine.works if _engine else 0
    taken = _engine.taken if _engine else 0
    last_name = _engine.last_name if _engine else ""
    p_total = len(_engine.proxies) if (_engine and _engine.proxies and _engine.proxies[0]) else 0
    p_bad = len(_engine.proxies_bad) if _engine else 0
    p_tested = _engine.p_tested_count if _engine else 0
    p_unique = len(set(_engine.proxies)) if (_engine and _engine.proxies and _engine.proxies[0]) else 0
    
    msg = ""
    if _status == "checking proxies":
        msg = f"Testing Proxies: {p_tested}/{p_unique}"
    elif _status == "running":
        msg = f"Checking: {last_name} | {rps} RPS"
    elif _status == "finished":
        msg = "Scan Complete!"
    elif _status == "initializing":
        msg = "Warming up engine..."
    
    eta_seconds = 0
    if rps > 0 and _total > _done:
        eta_seconds = int((_total - _done) / rps)

    with _lock:
        recent_hits = _hits[-50:]  # last 50 hits

    return jsonify({
        "status": _status,
        "works": works,
        "taken": taken,
        "rps": rps,
        "done": _done,
        "total": _total,
        "elapsed": elapsed,
        "eta_seconds": eta_seconds,
        "last_name": last_name,
        "proxies_total": p_total,
        "proxies_ok": max(0, p_total - p_bad),
        "proxies_tested": p_tested,
        "proxies_unique": p_unique,
        "message": msg,
        "hits": recent_hits,
        "history": _engine.history if _engine else [],
    })

@app.route("/start", methods=["POST"])
def start_scan():
    global _status, _scan_thread, _engine, _done, _total, _hits, _start_ts
    if _status == "running":
        return jsonify({"error": "Already running"}), 400
    
    cfg = request.get_json(force=True, silent=True) or load_config()
    save_config(cfg)

    # Reset state
    with _lock:
        _hits = []
    _done = 0; _total = 0; _start_ts = 0.0

    _status = "initializing"
    _scan_thread = threading.Thread(target=_run_event_loop, args=(cfg,), daemon=True)
    _scan_thread.start()
    return jsonify({"ok": True})

@app.route("/reset_history", methods=["POST"])
def reset_history():
    global _engine
    if _engine: _engine.history = []
    return jsonify({"ok": True})

@app.route("/stop", methods=["POST"])
def stop_scan():
    global _engine, _status
    if _engine:
        _engine.stop_event.set()
    _status = "stopped"
    return jsonify({"ok": True})

@app.route("/config", methods=["POST"])
def update_config():
    cfg = request.get_json(force=True, silent=True) or {}
    save_config(cfg)
    # Save proxies if provided
    if "proxies" in cfg:
        with open("data/proxies.txt", "w") as f: f.write("\n".join(cfg.pop("proxies", [])))
        save_config(cfg)
    return jsonify({"ok": True})

@app.route("/config", methods=["GET"])
def get_config():
    cfg = load_config()
    proxies = []
    try:
        if Path("data/proxies.txt").exists():
            proxies = Path("data/proxies.txt").read_text().splitlines()
    except: pass
    cfg["proxies"] = proxies
    return jsonify(cfg)

# ─── Async scan runner ────────────────────────────────────────────────────────
def _run_event_loop(cfg: dict):
    asyncio.run(_main_async(cfg))

async def _main_async(cfg: dict):
    global _engine, _done, _total, _hits, _start_ts, _status
    try:
        length = cfg.get("username_length", 4)
        n_threads = cfg.get("threads", 100)
        timeout = cfg.get("timeout", 10)
        remove_prox = cfg.get("remove_proxies", True)

        # Load/gen combos
        combos = []
        try:
            if Path("data/names_to_check.txt").exists():
                with open("data/names_to_check.txt") as f:
                    combos = [l.strip() for l in f if l.strip()]
        except: pass

        if not combos or len(combos[0]) != length:
            combos = generate_combos(length)
            with open("data/names_to_check.txt", "w") as f:
                f.write("\n".join(combos))

        if len(combos) > 500_000:
            combos = random.sample(combos, 500_000)

        _total = len(combos)

        # Proxies
        proxies = []
        try:
            if Path("data/proxies.txt").exists():
                proxies = [l.strip() for l in Path("data/proxies.txt").read_text().splitlines() if l.strip()]
        except: pass

        rate_delay = float(cfg.get("rate_limit_delay", 0.1))
        max_conc   = int(cfg.get("max_concurrent", 50))
        _engine = AsyncChecker(proxies, timeout, remove_prox,
                               rate_limit_delay=rate_delay,
                               max_concurrent=max_conc)
        _start_ts = time()

        async with aiohttp.ClientSession() as session:
            # Proxy Health Check Phase
            if cfg.get("health_check"):
                _status = "checking proxies"
                await _engine.test_proxies(session)

            _status = "running"
            asyncio.create_task(_engine.rps_loop())
            
            queue: asyncio.Queue = asyncio.Queue()
            p_cycle = itertools.cycle(proxies if (proxies and proxies[0]) else [None])
            for c in combos:
                await queue.put((c, next(p_cycle)))

            workers = [asyncio.create_task(_worker(session, queue)) for _ in range(n_threads)]
            await queue.join()
            for w in workers: w.cancel()

        if _status == "running":
            _status = "finished"
    except Exception as e:
        _status = "error"
        print(f"[Server Error] {e}")

async def _worker(session: aiohttp.ClientSession, queue: asyncio.Queue):
    global _done, _hits
    try:
        while _engine and not _engine.stop_event.is_set():
            name, proxy = await queue.get()
            try:
                hit, resp = await _engine.check_one(session, name, proxy)
                
                if hit is None:
                    # Failed to get a definitive answer (all retries failed)
                    # Put back in queue to try with a different proxy/later
                    await asyncio.sleep(1)
                    await queue.put((name, _engine._next_proxy()))
                    queue.task_done()
                    continue

                _done += 1
                if hit is True:
                    with _lock:
                        _hits.append(name)
                    Path("results").mkdir(exist_ok=True)
                    with open("results/hits.txt", "a") as f:
                        f.write(name + "\n")
                
                queue.task_done()
            except Exception as e:
                # If something went horribly wrong in the engine call
                await asyncio.sleep(1)
                await queue.put((name, _engine._next_proxy()))
                queue.task_done()
    except: pass

# ─── Entry point ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    os.makedirs("data", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    os.makedirs("results", exist_ok=True)
    print("[CloudChecker API] Starting on http://localhost:5000")
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
