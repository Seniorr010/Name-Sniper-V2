"""
CloudChecker Pro — Flask API Backend
Orchestrates the asynchronous scanning engine and provides a localized REST interface 
for the CustomTkinter GUI. Built for concurrency and stability.
"""

import asyncio
import itertools
import json
import os
import threading
from functools import wraps
from pathlib import Path
from time import time

import aiohttp
from flask import Flask, jsonify, request

from src.checker.combos import load_or_generate
from src.checker.engine import AsyncChecker
from src.config import (
    get_api_key,
    get_hits_path,
    get_names_path,
    get_project_root,
    get_webhook_url,
    list_profiles,
    load_config,
    load_profile,
    save_config,
    save_profile,
)
from src.logger import log


class ScanManager:
    """
    Centralized state container for the scanning lifecycle.
    Prevents global state pollution and ensures thread-safe metric tracking.
    """

    def __init__(self):
        self.engine: AsyncChecker | None = None
        self.scan_thread: threading.Thread | None = None
        self.start_ts: float = 0.0
        self.done: int = 0
        self.total: int = 0
        self.hits: list[str] = []
        self.status: str = "idle"         # idle, initializing, checking proxies, running, stopped
        self.last_proxy_stats: dict = {}  # Cached results from the last proxy health check
        self.lock = threading.Lock()      # Guards list and counter updates

    def reset(self):
        """Resets counters and state for a fresh scanning session."""
        with self.lock:
            self.hits = []
        self.done = 0
        self.total = 0
        self.start_ts = 0.0

    def increment_done(self):
        """Thread-safe increment of the 'completed' counter."""
        with self.lock:
            self.done += 1

    def add_hit(self, name: str):
        """Thread-safe addition of a successful username hit."""
        with self.lock:
            self.hits.append(name)

    def get_recent_hits(self, n: int = 50) -> list[str]:
        """Retrieves the last N hits for the GUI dashboard."""
        with self.lock:
            return list(self.hits[-n:])

    def get_status_dict(self) -> dict:
        """
        Compiles all current session metrics into a dictionary for the 
        GUI telemetry update task.
        """
        elapsed = int(time() - self.start_ts) if self.start_ts else 0
        eng = self.engine
        rps = eng.rps if eng else 0
        works = eng.works if eng else 0
        taken = eng.taken if eng else 0
        last_name = eng.last_name if eng else ""
        p_total = len(eng.pm.proxies) if (eng and eng.pm.proxies) else 0
        p_bad = sum(1 for p in eng.pm.proxies if p.is_dead) if eng else 0
        p_tested = eng.p_tested_count if eng else 0
        p_unique = len(set(p.addr for p in eng.pm.proxies if p.addr)) if (eng and eng.pm.proxies) else 0

        # Construct a user-friendly status message
        msg = ""
        if self.status == "checking proxies":
            msg = f"Testing Proxies: {p_tested}/{p_unique}"
        elif self.status == "running":
            msg = f"Checking: {last_name} | {rps} RPS"
        elif self.status == "finished":
            msg = "Scan Complete!"
        elif self.status == "initializing":
            msg = "Warming up engine..."

        eta_seconds = 0
        if rps > 0 and self.total > self.done:
            eta_seconds = int((self.total - self.done) / rps)

        # Dashboard Telemetry (Active/Jailed/Dead counts)
        telemetry = {"active": 0, "jailed": 0, "dead": 0}
        if eng and eng.pm:
            telemetry = eng.pm.get_telemetry()
        elif self.last_proxy_stats:
            for p in self.last_proxy_stats.values():
                st = p.get("status", "pending")
                if st == "active": telemetry["active"] += 1
                elif st == "jailed": telemetry["jailed"] += 1
                elif st == "dead": telemetry["dead"] += 1

        return {
            "status": self.status,
            "works": works,
            "taken": taken,
            "rps": rps,
            "done": self.done,
            "total": self.total,
            "elapsed": elapsed,
            "eta_seconds": eta_seconds,
            "last_name": last_name,
            "proxies_total": p_total,
            "proxies_ok": max(0, p_total - p_bad),
            "proxies_tested": p_tested,
            "proxies_unique": p_unique,
            "telemetry": telemetry,
            "message": msg,
            "hits": self.get_recent_hits(),
            "history": list(eng.history) if eng else [],
        }


# Global instance for shared state across endpoints
mgr = ScanManager()


def create_app() -> Flask:
    """Factory function for the Flask application."""
    app = Flask(__name__)

    # Restrict Cross-Origin Resource Sharing to localhost for security
    try:
        from flask_cors import CORS
        CORS(app, origins=["http://127.0.0.1:*", "http://localhost:*"])
    except ImportError:
        log.warning("flask-cors not installed — CORS headers disabled.")

    expected_key = get_api_key()

    def require_auth(f):
        """Decorator to enforce API Key authentication across specific endpoints."""
        import inspect
        if inspect.iscoroutinefunction(f):
            @wraps(f)
            async def decorated(*args, **kwargs):
                key = request.headers.get("X-API-Key", "")
                if expected_key != "dev-key-change-me" and key != expected_key:
                    return jsonify({"error": "Unauthorized"}), 401
                return await f(*args, **kwargs)
        else:
            @wraps(f)
            def decorated(*args, **kwargs):
                key = request.headers.get("X-API-Key", "")
                if expected_key != "dev-key-change-me" and key != expected_key:
                    return jsonify({"error": "Unauthorized"}), 401
                return f(*args, **kwargs)
        return decorated

    @app.errorhandler(Exception)
    def handle_exception(e):
        """Centralized error handler for logging unhandled API exceptions."""
        import traceback
        log.error("Unhandled API Error: %s\n%s", e, traceback.format_exc())
        return jsonify({"error": str(e)}), 500

    # ── API Endpoints ───────────────────────────────────────────────────────

    @app.route("/status")
    def status():
        """Returns the current engine telemetry and hit summaries."""
        return jsonify(mgr.get_status_dict())

    @app.route("/start", methods=["POST"])
    @require_auth
    def start_scan():
        """Initiates the scanning thread if not already running."""
        if mgr.status == "running":
            return jsonify({"error": "Already running"}), 400

        cfg = request.get_json(force=True, silent=True) or load_config()
        save_config(cfg)
        mgr.reset()
        mgr.status = "initializing"
        # Offload the heavy async event loop to a dedicated background thread
        mgr.scan_thread = threading.Thread(target=_run_event_loop, args=(cfg,), daemon=True)
        mgr.scan_thread.start()
        return jsonify({"ok": True})

    @app.route("/reset_history", methods=["POST"])
    @require_auth
    def reset_history():
        """Clears the live history feed on the Dashboard."""
        if mgr.engine:
            mgr.engine.history.clear()
        return jsonify({"ok": True})

    @app.route("/stop", methods=["POST"])
    @require_auth
    def stop_scan():
        """Signals the background engine to cease operations."""
        if mgr.engine:
            mgr.engine.stop_event.set()
        mgr.status = "stopped"
        return jsonify({"ok": True})

    @app.route("/config", methods=["POST"])
    @require_auth
    def update_config():
        """Updates and persists the application settings."""
        cfg = request.get_json(force=True, silent=True) or {}
        if "proxies" in cfg:
            proxies_path = get_project_root() / "data" / "proxies.txt"
            proxies_path.write_text("\n".join(cfg.pop("proxies", [])), encoding="utf-8")
        save_config(cfg)
        return jsonify({"ok": True})

    @app.route("/wordlist/status")
    @require_auth
    def wordlist_status():
        """Returns a paginated view of the wordlist with check statuses."""
        names_path = get_names_path()
        if not names_path.exists():
            return jsonify({"names": [], "total": 0})
        
        limit = request.args.get("limit", 2000, type=int)
        offset = request.args.get("offset", 0, type=int)
        
        all_names = names_path.read_text(encoding="utf-8").splitlines()
        total = len(all_names)
        sample = all_names[offset : offset + limit]
        
        checked_path = get_project_root() / "data" / "checked.txt"
        hits_path = get_project_root() / "results" / "hits.txt"
        
        checked = set(checked_path.read_text(encoding="utf-8").splitlines()) if checked_path.exists() else set()
        hits = set(hits_path.read_text(encoding="utf-8").splitlines()) if hits_path.exists() else set()
        
        results = []
        for name in sample:
            name = name.strip()
            if not name: continue
            st = "pending"
            if name in hits: st = "available"
            elif name in checked: st = "taken"
            results.append({"name": name, "status": st})
            
        return jsonify({"names": results, "total": total, "offset": offset, "limit": limit})

    @app.route("/wordlist/regenerate", methods=["POST"])
    @require_auth
    def wordlist_regenerate():
        """Forces the wordlist generator to recreate the names_to_check.txt file."""
        if mgr.status in ("running", "checking proxies"):
            return jsonify({"error": "Cannot regenerate while scan is active."}), 400
        
        cfg = load_config()
        length = cfg.get("username_length", 4)
        names_path = get_names_path()
        try:
            load_or_generate(names_path, length, cfg=cfg, force_regenerate=True)
            return jsonify({"ok": True})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route("/proxies/status")
    @require_auth
    def proxy_status():
        """Returns the raw proxy list and real-time health statistics."""
        root = get_project_root()
        path = root / "data" / "proxies.txt"
        raw_proxies = [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []

        stats = mgr.last_proxy_stats.copy()
        
        # Identify duplicates in the raw list and flag them as dead
        seen_raw = set()
        for p in raw_proxies:
            if p in seen_raw:
                stats[p] = {
                    "status": "dead",
                    "latency": 0,
                    "success": 0,
                    "fail": 0,
                    "jailed": False,
                    "message": "Duplicate Proxy"
                }
                mgr.last_proxy_stats[p] = stats[p]
            seen_raw.add(p)

        if mgr.engine and mgr.engine.pm:
            for p_stat in mgr.engine.pm.proxies:
                if p_stat.addr:
                    # Don't overwrite 'Duplicate Proxy' status if it's already set
                    if p_stat.addr in stats and stats[p_stat.addr].get("message") == "Duplicate Proxy":
                        continue
                        
                    stats[p_stat.addr] = {
                        "status": p_stat.status,
                        "latency": p_stat.latency,
                        "success": p_stat.success,
                        "fail": p_stat.fail,
                        "jailed": p_stat.is_jailed
                    }
                    mgr.last_proxy_stats[p_stat.addr] = stats[p_stat.addr]
        
        return jsonify({"raw": raw_proxies, "stats": stats})

    @app.route("/proxies/update", methods=["POST"])
    @require_auth
    def proxy_update():
        """Overwrites the proxies.txt file with a new list, ensuring uniqueness."""
        data = request.get_json()
        raw_proxies = data.get("proxies", [])
        
        # Deduplicate while preserving order
        unique_proxies = []
        seen = set()
        for p in raw_proxies:
            p = p.strip()
            if p and p not in seen:
                unique_proxies.append(p)
                seen.add(p)
                
        path = get_project_root() / "data" / "proxies.txt"
        path.write_text("\n".join(unique_proxies), encoding="utf-8")
        return jsonify({"ok": True, "count": len(unique_proxies)})

    @app.route("/proxies/test", methods=["POST"])
    @require_auth
    def proxy_test():
        """Triggers a background connectivity test for all proxies."""
        async def _test_wrapper():
            if mgr.engine:
                mgr.status = "checking proxies"
                async with aiohttp.ClientSession() as session:
                    await mgr.engine.test_proxies(session)
                mgr.status = "idle" 
                return {"ok": True}
            
            # Temporary engine for idle health checks
            path = get_project_root() / "data" / "proxies.txt"
            if not path.exists(): return {"error": "No proxies to test"}
            
            proxies = [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
            temp_engine = AsyncChecker(proxies=proxies)
            async with aiohttp.ClientSession() as session:
                await temp_engine.test_proxies(session)
                
            results = {s.addr: {"status": s.status, "latency": s.latency, "success": 0, "fail": 0, "jailed": False} for s in temp_engine.pm.proxies if s.addr}
            mgr.last_proxy_stats.update(results)
            return {"ok": True, "stats": results}

        try:
            res = asyncio.run(_test_wrapper())
            return jsonify(res), (400 if "error" in res else 200)
        except Exception as e:
            log.error("Proxy test failure: %s", e, exc_info=True)
            return jsonify({"error": str(e)}), 500

    @app.route("/proxies/cleanup", methods=["POST"])
    @require_auth
    def proxy_cleanup():
        """Removes all proxies marked as 'dead' from the persistent list and engine."""
        root = get_project_root()
        path = root / "data" / "proxies.txt"
        
        # 1. Identify live (non-dead) proxies from the current engine state
        live_addrs = []
        if mgr.engine and mgr.engine.pm:
            live_addrs = [p.addr for p in mgr.engine.pm.proxies if not p.is_dead and p.addr]
        elif mgr.last_proxy_stats:
            live_addrs = [addr for addr, stat in mgr.last_proxy_stats.items() if stat.get("status") != "dead"]
        else:
            return jsonify({"error": "No proxy health data available. Run a test first."}), 400

        # 2. Persist the filtered list, ensuring uniqueness
        unique_live = []
        seen = set()
        for addr in live_addrs:
            if addr not in seen:
                unique_live.append(addr)
                seen.add(addr)

        path.write_text("\n".join(unique_live), encoding="utf-8")
        
        # 3. Synchronize live engine if running
        if mgr.engine:
            # Re-initialize ProxyManager with the filtered list
            mgr.engine.pm = AsyncChecker(proxies=unique_live).pm # Efficient reuse of PM logic
            
        return jsonify({"ok": True, "removed_count": len(mgr.last_proxy_stats) - len(unique_live)})

    @app.route("/proxies/deduplicate", methods=["POST"])
    @require_auth
    def proxy_deduplicate():
        """Removes all duplicate proxy strings from the persistent list."""
        root = get_project_root()
        path = root / "data" / "proxies.txt"
        if not path.exists(): return jsonify({"error": "No proxies found"}), 404
        
        lines = path.read_text(encoding="utf-8").splitlines()
        original_count = len(lines)
        
        unique = []
        seen = set()
        for l in lines:
            l = l.strip()
            if l and l not in seen:
                unique.append(l)
                seen.add(l)
        
        path.write_text("\n".join(unique), encoding="utf-8")
        
        # Sync engine
        if mgr.engine:
            mgr.engine.pm = AsyncChecker(proxies=unique).pm
            
        return jsonify({"ok": True, "removed_count": original_count - len(unique)})

    @app.route("/config", methods=["GET"])
    def get_config():
        """Retrieves and merges current config with the raw proxy list."""
        cfg = load_config()
        proxies_path = get_project_root() / "data" / "proxies.txt"
        cfg["proxies"] = proxies_path.read_text(encoding="utf-8").splitlines() if proxies_path.exists() else []
        return jsonify(cfg)

    @app.route("/clear_progress")
    @require_auth
    def clear_progress():
        """Resets the 'checked' status for all usernames by deleting checked.txt."""
        path = get_project_root() / "data" / "checked.txt"
        if path.exists(): path.unlink()
        return jsonify({"status": "ok"})

    # ── Profile Management ──────────────────────────────────────────────────

    @app.route("/profiles")
    @require_auth
    def get_profiles():
        """Returns a list of saved configuration profiles."""
        return jsonify(list_profiles())

    @app.route("/profiles/save", methods=["POST"])
    @require_auth
    def save_new_profile():
        """Persists the current configuration as a named profile."""
        data = request.get_json()
        name = data.get("name")
        cfg = data.get("cfg")
        if not name or not cfg:
            return jsonify({"error": "Missing name or cfg"}), 400
        save_profile(name, cfg)
        return jsonify({"ok": True})

    @app.route("/profiles/load", methods=["POST"])
    @require_auth
    def load_named_profile_api():
        """Loads a specific profile by name."""
        data = request.get_json()
        name = data.get("name")
        if not name:
            return jsonify({"error": "Missing profile name"}), 400
        cfg = load_profile(name)
        if cfg is None:
            return jsonify({"error": "Profile not found"}), 404
        return jsonify(cfg)

    # ── Token Management ────────────────────────────────────────────────────

    @app.route("/tokens/status")
    @require_auth
    def token_status():
        """Returns the raw token list from data/tokens.txt."""
        path = get_project_root() / "data" / "tokens.txt"
        raw_tokens = [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []
        return jsonify({"raw": raw_tokens})

    @app.route("/tokens/update", methods=["POST"])
    @require_auth
    def token_update():
        """Overwrites the tokens.txt file with a new list."""
        data = request.get_json()
        tokens = data.get("tokens", [])
        path = get_project_root() / "data" / "tokens.txt"
        path.write_text("\n".join(tokens), encoding="utf-8")
        
        # Optionally update the live engine's token cycle if it exists
        if mgr.engine:
            mgr.engine.claim_tokens = tokens
            import itertools
            mgr.engine._token_cycle = itertools.cycle(tokens) if tokens else None
            
        return jsonify({"ok": True})

    return app


def _run_event_loop(cfg: dict):
    """Wrapper for asyncio entry point."""
    asyncio.run(_main_async(cfg))


async def _main_async(cfg: dict):
    """
    Main orchestrator for the asynchronous scan session.
    Loads data, initializes the engine, and manages the worker cluster.
    """
    try:
        # ── Initialization ──────────────────────────────────────────
        length = cfg.get("username_length", 4)
        n_workers = cfg.get("threads", 100)
        timeout = cfg.get("timeout", 10)
        remove_prox = cfg.get("remove_proxies", True)

        checked_path = get_project_root() / "data" / "checked.txt"
        exclude_set = set(checked_path.read_text(encoding="utf-8").splitlines()) if checked_path.exists() else set()

        names_path = get_names_path()
        combos = load_or_generate(names_path, length, cfg=cfg, exclude_set=exclude_set)
        mgr.total = len(combos)

        proxies_path = get_project_root() / "data" / "proxies.txt"
        proxies = [l.strip() for l in proxies_path.read_text(encoding="utf-8").splitlines() if l.strip()] if proxies_path.exists() else []

        # Initialize the Scanning Engine
        mgr.engine = AsyncChecker(
            proxies=proxies,
            timeout=timeout,
            remove_proxies=remove_prox,
            rate_limit_delay=float(cfg.get("rate_limit_delay", 0.1)),
            max_concurrent=int(cfg.get("max_concurrent", 50)),
            webhook_url=cfg.get("webhook") or get_webhook_url(),
            claim_tokens=[l.strip() for l in (get_project_root() / "data" / "tokens.txt").read_text(encoding="utf-8").splitlines() if l.strip()] if (get_project_root() / "data" / "tokens.txt").exists() else [],
            auto_claim=cfg.get("auto_claim", False)
        )
        mgr.start_ts = time()

        async with aiohttp.ClientSession() as session:
            if cfg.get("health_check", True):
                mgr.status = "checking proxies"
                await mgr.engine.test_proxies(session)

            mgr.status = "running"
            asyncio.create_task(mgr.engine.rps_loop())

            # ── Queue Management ────────────────────────────────────
            # PriorityQueue is used to prioritize re-queued (failed) names
            queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
            p_cycle = itertools.cycle(proxies if (proxies and proxies[0]) else [None])
            
            import random as rand
            rand.shuffle(combos)  # Double shuffle for maximum pattern randomization
            rand.shuffle(combos)
            
            # Launch worker cluster first to start processing immediately
            workers = [asyncio.create_task(_worker(session, queue)) for _ in range(n_workers)]

            for c in combos:
                # Default priority 10; lower values (re-queued items) take precedence.
                await queue.put((10, rand.random(), (c, next(p_cycle))))

            await queue.join()
            for w in workers: w.cancel()

        if mgr.status == "running":
            mgr.status = "finished"
            log.info("Scan finished successfully. Total Hits: %d", len(mgr.hits))

    except Exception as e:
        mgr.status = "error"
        log.error("Fatal scan coordinator error: %s", e, exc_info=True)


async def _worker(session: aiohttp.ClientSession, queue: asyncio.PriorityQueue):
    """
    Individual scanning worker.
    Fetches names from the priority queue and handles result persistence.
    """
    try:
        import random
        while mgr.engine and not mgr.engine.stop_event.is_set():
            priority, _, (name, proxy) = await queue.get()
            try:
                hit, resp = await mgr.engine.check_one(session, name, proxy)

                if hit is None:
                    # Retry Logic: Re-queue with higher priority (5) and a new proxy
                    await asyncio.sleep(0.5)
                    await queue.put((5, random.random(), (name, mgr.engine.pm.get_proxy())))
                    queue.task_done()
                    continue

                mgr.increment_done()
                
                # Persistence: Mark as checked
                with open(get_project_root() / "data" / "checked.txt", "a", encoding="utf-8") as f:
                    f.write(name + "\n")

                if hit is True:
                    mgr.add_hit(name)
                    hits_path = get_hits_path()
                    hits_path.parent.mkdir(exist_ok=True)
                    with open(hits_path, "a", encoding="utf-8") as f:
                        f.write(name + "\n")

                queue.task_done()
            except Exception as e:
                log.warning("Worker failure for %s: %s", name, e)
                await queue.put((5, random.random(), (name, mgr.engine.pm.get_proxy())))
                queue.task_done()
    except asyncio.CancelledError:
        pass


def run_server():
    """Server entry point — ensures directories exist before starting Flask."""
    root = get_project_root()
    for d in ("data", "logs", "results"): (root / d).mkdir(exist_ok=True)
    app = create_app()
    log.info("CloudChecker API starting on http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)


if __name__ == "__main__":
    run_server()
