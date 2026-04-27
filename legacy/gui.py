"""
CloudChecker Pro — Lightweight GUI Client (gui.py)
Communicates with server.py via HTTP.
Zero heavy work in GUI process — zero freezing.
Run: python server.py first, then python gui.py
     Or just use: run.bat
"""

import customtkinter as ctk
import threading
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from time import time

import requests

# ─────────────────────────────────────────────────────────────────────────────
#  Theme
# ─────────────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ACCENT       = "#00d4ff"
BG_DARK      = "#0b0b0f"
BG_CARD      = "#13131a"
BG_SIDEBAR   = "#0f0f16"
BG_INPUT     = "#1a1a24"
TEXT_PRIMARY = "#f0f0f0"
TEXT_DIM     = "#6b6b80"
GREEN        = "#22c55e"
RED_C        = "#ef4444"
YELLOW       = "#facc15"

API = "http://127.0.0.1:5000"
CONFIG_PATH  = "data/config.json"

# ─────────────────────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────────────────────
def api(method: str, path: str, **kw):
    """Silent API call — returns None on any error."""
    try:
        r = requests.request(method, API + path, timeout=2, **kw)
        return r.json()
    except: return None

def load_config() -> dict:
    Path("data").mkdir(exist_ok=True)
    if not Path(CONFIG_PATH).exists():
        with open(CONFIG_PATH, "w") as f: f.write("{}")
    with open(CONFIG_PATH) as f:
        try: return json.load(f)
        except: return {}

def make_card(parent, title: str, value: str = "0", accent: str = ACCENT) -> tuple:
    frame = ctk.CTkFrame(parent, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color="#1e1e2e")
    frame.grid_propagate(False)
    ctk.CTkLabel(frame, text=title, font=("Segoe UI", 11), text_color=TEXT_DIM).pack(pady=(14, 2))
    lbl = ctk.CTkLabel(frame, text=value, font=("Segoe UI", 25, "bold"), text_color=accent)
    lbl.pack(pady=(0, 14))
    return frame, lbl

# ─────────────────────────────────────────────────────────────────────────────
#  App
# ─────────────────────────────────────────────────────────────────────────────
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("CloudChecker Pro  v2.0")
        self.geometry("1100x700")
        self.minsize(950, 600)
        self.configure(fg_color=BG_DARK)

        self._known_hits: set = set()
        self._cfg = load_config()

        self._build_sidebar()
        self._build_content()
        self._show_panel("dashboard")
        self.after(500, self._poll_status)

    # ─── SIDEBAR ──────────────────────────────────────────────────────────
    def _build_sidebar(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sb = ctk.CTkFrame(self, width=220, fg_color=BG_SIDEBAR, corner_radius=0)
        sb.grid(row=0, column=0, sticky="nsew")
        sb.grid_propagate(False)

        logo_f = ctk.CTkFrame(sb, fg_color="transparent")
        logo_f.pack(fill="x", pady=(28, 10), padx=18)
        ctk.CTkLabel(logo_f, text="⚡ Cloud", font=("Segoe UI", 20, "bold"), text_color=ACCENT, anchor="w").pack(fill="x")
        ctk.CTkLabel(logo_f, text="Pro Checker", font=("Segoe UI", 18, "bold"), text_color=TEXT_PRIMARY, anchor="w").pack(fill="x")

        self._last_name_lbl = ctk.CTkLabel(sb, text="Checking: ---", font=("Consolas", 11), text_color=TEXT_DIM)
        self._last_name_lbl.pack(fill="x", pady=(10, 0), padx=20)

        ctk.CTkFrame(sb, height=1, fg_color="#1e1e2e").pack(fill="x", padx=16, pady=14)

        nav = [("🏠  Dashboard", "dashboard"), ("⚙️  Settings", "settings"), ("📋  Logs", "logs")]
        self._nav_btns = {}
        for text, key in nav:
            btn = ctk.CTkButton(sb, text=text, anchor="w", fg_color="transparent", hover_color="#1e1e2e",
                                 height=44, corner_radius=10, command=lambda k=key: self._show_panel(k))
            btn.pack(fill="x", padx=12, pady=2)
            self._nav_btns[key] = btn

        ctk.CTkFrame(sb, fg_color="transparent").pack(expand=True)
        self._proxy_lbl = ctk.CTkLabel(sb, text="Proxies: 0/0 OK", font=("Segoe UI", 10), text_color=TEXT_DIM)
        self._proxy_lbl.pack(pady=(10, 0))
        self._status_lbl = ctk.CTkLabel(sb, text="● Idle", font=("Segoe UI", 11, "bold"), text_color=TEXT_DIM)
        self._status_lbl.pack(pady=(5, 30))

    # ─── CONTENT ──────────────────────────────────────────────────────────
    def _build_content(self):
        self._content = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        self._content.grid(row=0, column=1, sticky="nsew")
        self._content.grid_columnconfigure(0, weight=1)
        self._content.grid_rowconfigure(0, weight=1)
        self._panels = {
            "dashboard": self._build_dashboard(self._content),
            "settings":  self._build_settings(self._content),
            "logs":      self._build_logs(self._content),
        }

    def _build_dashboard(self, parent):
        f = ctk.CTkFrame(parent, fg_color=BG_DARK)
        f.grid_columnconfigure(0, weight=1)

        hdr = ctk.CTkFrame(f, fg_color="transparent")
        hdr.pack(fill="x", padx=30, pady=(24, 10))
        ctk.CTkLabel(hdr, text="Dashboard", font=("Segoe UI", 26, "bold"), text_color=TEXT_PRIMARY).pack(side="left")
        self._eta_lbl = ctk.CTkLabel(hdr, text="ETA: --:--:--", font=("Segoe UI", 11), text_color=TEXT_DIM)
        self._eta_lbl.pack(side="right", pady=(10, 0))
        self._api_lbl = ctk.CTkLabel(hdr, text="⬤ API: checking...", font=("Segoe UI", 10), text_color=YELLOW)
        self._api_lbl.pack(side="right", padx=16, pady=(10, 0))

        # Progress & Activity
        self._prog_frame = ctk.CTkFrame(f, fg_color="transparent")
        self._prog_frame.pack(fill="x", padx=30, pady=(10, 0))
        self._activity_lbl = ctk.CTkLabel(self._prog_frame, text="Ready to start.", font=("Segoe UI", 12), text_color=TEXT_PRIMARY)
        self._activity_lbl.pack(side="left")
        self._prog_val = ctk.CTkLabel(self._prog_frame, text="0 / 0 (0%)", font=("Segoe UI", 11), text_color=TEXT_DIM)
        self._prog_val.pack(side="right")
        
        self._pbar = ctk.CTkProgressBar(f, height=12, fg_color="#1e1e2e", progress_color=ACCENT)
        self._pbar.pack(fill="x", padx=30, pady=(8, 20))
        self._pbar.set(0)

        m = ctk.CTkFrame(f, fg_color="transparent"); m.pack(fill="x", padx=24, pady=10)
        for i in range(4): m.grid_columnconfigure(i, weight=1, uniform="m")
        c1, self._v_avail = make_card(m, "Available", "0", GREEN)
        c2, self._v_taken = make_card(m, "Taken", "0", RED_C)
        c3, self._v_rps   = make_card(m, "RPS", "0", ACCENT)
        c4, self._v_time  = make_card(m, "Elapsed", "0s", YELLOW)
        c1.grid(row=0, column=0, padx=6, pady=5, sticky="nsew")
        c2.grid(row=0, column=1, padx=6, pady=5, sticky="nsew")
        c3.grid(row=0, column=2, padx=6, pady=5, sticky="nsew")
        c4.grid(row=0, column=3, padx=6, pady=5, sticky="nsew")

        res = ctk.CTkFrame(f, fg_color="transparent")
        res.pack(fill="both", expand=True, padx=30, pady=(10, 20))
        res.grid_columnconfigure(0, weight=3) # Attempts
        res.grid_columnconfigure(1, weight=2) # Hits
        res.grid_rowconfigure(0, weight=1)

        # Left: Live Attempts
        att_f = ctk.CTkFrame(res, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color="#1e1e2e")
        att_f.grid(row=0, column=0, padx=(0, 10), sticky="nsew")
        hdr_att = ctk.CTkFrame(att_f, fg_color="transparent"); hdr_att.pack(fill="x", padx=10)
        ctk.CTkLabel(hdr_att, text="⚡ Live Attempts", font=("Segoe UI", 13, "bold"), text_color=ACCENT).pack(side="left", pady=10)
        ctk.CTkButton(hdr_att, text="Clear", width=40, height=22, font=("Segoe UI", 10), fg_color="#1e1e2e", command=self._clear_history).pack(side="right")
        
        self._att_list = ctk.CTkScrollableFrame(att_f, fg_color="transparent", height=200)
        self._att_list.pack(fill="both", expand=True, padx=5, pady=(0, 5))

        # Right: Available Hits
        hit_f = ctk.CTkFrame(res, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color="#1e1e2e")
        hit_f.grid(row=0, column=1, sticky="nsew")
        hdr_hit = ctk.CTkFrame(hit_f, fg_color="transparent")
        hdr_hit.pack(fill="x", padx=10)
        ctk.CTkLabel(hdr_hit, text="💎 Available", font=("Segoe UI", 13, "bold"), text_color=GREEN).pack(side="left", pady=10)
        ctk.CTkButton(hdr_hit, text="CSV", width=40, height=22, font=("Segoe UI", 10), fg_color="#1e1e2e", command=self._export_csv).pack(side="right", padx=2)
        ctk.CTkButton(hdr_hit, text="Clr", width=35, height=22, font=("Segoe UI", 10), fg_color="#1e1e2e", command=self._clear_results).pack(side="right")
        
        self._hit_list = ctk.CTkScrollableFrame(hit_f, fg_color="transparent", height=200)
        self._hit_list.pack(fill="both", expand=True, padx=5, pady=(0, 5))

        self._known_history_ids = set() # To avoid duplication in live feed

        btns = ctk.CTkFrame(f, fg_color="transparent"); btns.pack(fill="x", padx=30, pady=(0, 24))
        self._start_btn = ctk.CTkButton(btns, text="▶ START SCAN", font=("Segoe UI", 14, "bold"), fg_color=GREEN, hover_color="#16a34a", height=50, command=self._start_scan)
        self._start_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))
        self._stop_btn = ctk.CTkButton(btns, text="■ STOP", font=("Segoe UI", 14, "bold"), fg_color=RED_C, hover_color="#b91c1c", height=50, command=self._stop_scan, state="disabled")
        self._stop_btn.pack(side="left", expand=True, fill="x")
        return f

    def _build_settings(self, parent):
        f = ctk.CTkFrame(parent, fg_color=BG_DARK); f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(f, text="Settings", font=("Segoe UI", 26, "bold")).grid(row=0, column=0, sticky="w", padx=30, pady=24)
        s = ctk.CTkScrollableFrame(f, fg_color=BG_DARK)
        s.grid(row=1, column=0, sticky="nsew", padx=10); f.grid_rowconfigure(1, weight=1); s.grid_columnconfigure(0, weight=1)

        def row(t):
            ctk.CTkLabel(s, text=t, font=("Segoe UI", 12, "bold"), text_color=ACCENT).pack(anchor="w", padx=20, pady=(15, 5))
            ctk.CTkFrame(s, height=1, fg_color="#1e1e2e").pack(fill="x", padx=20)

        def field(t, default):
            ctk.CTkLabel(s, text=t, font=("Segoe UI", 11), text_color=TEXT_DIM).pack(anchor="w", padx=20, pady=(10, 0))
            e = ctk.CTkEntry(s, fg_color=BG_INPUT, border_color="#2a2a3a", height=38)
            e.pack(fill="x", padx=20, pady=5); e.insert(0, str(default)); return e

        row("🔍 SCANNER CONFIG")
        self._s_len  = field("Username Length", self._cfg.get("username_length", 4))
        self._s_thr  = field("Worker Threads (queue size)", self._cfg.get("threads", 100))
        self._s_conc = field("Max Concurrent Requests (Semaphore)", self._cfg.get("max_concurrent", 50))
        self._s_tmo  = field("Timeout per Request (sec)", self._cfg.get("timeout", 10))
        self._s_dly  = field("Rate Limit Delay between requests (sec, e.g. 0.1)", self._cfg.get("rate_limit_delay", 0.1))
        row("🔀 PROXIES")
        self._s_prox = ctk.CTkTextbox(s, height=150, fg_color=BG_INPUT, border_color="#2a2a3a", border_width=1)
        self._s_prox.pack(fill="x", padx=20, pady=10)
        try:
            if Path("data/proxies.txt").exists():
                self._s_prox.insert("0.0", Path("data/proxies.txt").read_text())
        except: pass
        
        self._s_rem_prox = ctk.CTkCheckBox(s, text="Remove bad proxies from rotation", checkbox_width=18, checkbox_height=18)
        self._s_rem_prox.pack(anchor="w", padx=20, pady=5)
        if self._cfg.get("remove_proxies", True): self._s_rem_prox.select()

        self._s_health = ctk.CTkCheckBox(s, text="Enable Proxy Health Check before scan", checkbox_width=18, checkbox_height=18)
        self._s_health.pack(anchor="w", padx=20, pady=5)
        if self._cfg.get("health_check", True): self._s_health.select()

        row("🔔 NOTIFICATIONS & UI")
        self._s_web = field("Discord Webhook URL", self._cfg.get("webhook", ""))
        
        self._s_notif = ctk.CTkCheckBox(s, text="Enable Windows Desktop Notifications", checkbox_width=18, checkbox_height=18)
        self._s_notif.pack(anchor="w", padx=20, pady=10)
        if self._cfg.get("notifications", True): self._s_notif.select()

        ctk.CTkLabel(s, text="Appearance Mode", font=("Segoe UI", 11), text_color=TEXT_DIM).pack(anchor="w", padx=20, pady=(10, 0))
        self._s_theme = ctk.CTkOptionMenu(s, values=["Dark", "Light"], fg_color=BG_INPUT, button_color="#2a2a3a", command=self._change_theme)
        self._s_theme.pack(anchor="w", padx=20, pady=5)
        self._s_theme.set(self._cfg.get("theme", "Dark"))
        ctk.CTkButton(s, text="SAVE & PUSH TO SERVER", font=("Segoe UI", 13, "bold"), fg_color=ACCENT, height=44, command=self._save_settings).pack(fill="x", padx=20, pady=30)
        return f

    def _build_logs(self, parent):
        f = ctk.CTkFrame(parent, fg_color=BG_DARK); f.grid_columnconfigure(0, weight=1); f.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(f, fg_color="transparent"); hdr.grid(row=0, column=0, sticky="ew", padx=30, pady=24)
        ctk.CTkLabel(hdr, text="System Logs", font=("Segoe UI", 26, "bold")).pack(side="left")
        ctk.CTkButton(hdr, text="Clear File", fg_color="#1e1e2e", text_color=RED_C, command=self._clear_logs).pack(side="right")
        ctk.CTkButton(hdr, text="Refresh", fg_color="#1e1e2e", command=self._refresh_logs).pack(side="right", padx=10)
        self._log_box = ctk.CTkTextbox(f, fg_color=BG_CARD, font=("Consolas", 11), state="disabled")
        self._log_box.grid(row=1, column=0, sticky="nsew", padx=30, pady=(0, 30)); self._refresh_logs(); return f

    # ─── ACTIONS ──────────────────────────────────────────────────────────
    def _show_panel(self, key):
        for k, p in self._panels.items(): p.grid_remove()
        self._panels[key].grid(row=0, column=0, sticky="nsew")
        for k, b in self._nav_btns.items():
            b.configure(fg_color="#1e1e2e" if k == key else "transparent", text_color=ACCENT if k == key else TEXT_PRIMARY)

    def _change_theme(self, new_theme):
        ctk.set_appearance_mode(new_theme.lower())
        self._log_msg(f"🎨 Theme changed to {new_theme}.")

    def _save_settings(self):
        cfg = {
            "username_length":  int(self._s_len.get() or 4),
            "threads":          int(self._s_thr.get() or 100),
            "max_concurrent":   int(self._s_conc.get() or 50),
            "timeout":          int(self._s_tmo.get() or 10),
            "rate_limit_delay": float(self._s_dly.get() or 0.1),
            "webhook":          self._s_web.get().strip() or None,
            "remove_proxies":   self._s_rem_prox.get(),
            "health_check":     self._s_health.get(),
            "notifications":    self._s_notif.get(),
            "theme":            self._s_theme.get()
        }
        proxy_lines = self._s_prox.get("0.0", "end").strip().splitlines()
        os.makedirs("data", exist_ok=True)
        with open("data/proxies.txt", "w") as f: f.write("\n".join(proxy_lines))
        import json
        with open("data/config.json", "w") as f: json.dump(cfg, f, indent=4)
        self._cfg = cfg
        payload = dict(cfg); payload["proxies"] = proxy_lines
        res = api("POST", "/config", json=payload)
        self._log_msg("✅ Settings saved and pushed to server." if res else "⚠️ Settings saved locally (server offline).")

    def _start_scan(self):
        self._save_settings()
        res = api("POST", "/start", json=self._cfg)
        if res and res.get("ok"):
            self._start_btn.configure(state="disabled"); self._stop_btn.configure(state="normal")
            self._status_lbl.configure(text="● Running", text_color=GREEN)
            self._log_msg("🚀 Scan started.")
        elif res and res.get("error"):
            self._log_msg(f"⚠️ {res['error']}")
        else:
            self._log_msg("❌ Cannot reach server. Is server.py running?")

    def _stop_scan(self):
        res = api("POST", "/stop")
        self._start_btn.configure(state="normal"); self._stop_btn.configure(state="disabled")
        self._status_lbl.configure(text="● Stopped", text_color=RED_C)
        if res: self._log_msg("■ Scan stopped.")

    # ─── STATUS POLLING (background thread → after on main thread) ────────
    def _poll_status(self):
        threading.Thread(target=self._fetch_status, daemon=True).start()

    def _fetch_status(self):
        data = api("GET", "/status")
        self.after(0, self._apply_status, data)

    def _apply_status(self, data: dict | None):
        if data is None:
            self._api_lbl.configure(text="⬤ API: offline", text_color=RED_C)
            self._activity_lbl.configure(text="Server disconnected.", text_color=RED_C)
        else:
            self._api_lbl.configure(text="⬤ API: online", text_color=GREEN)
            s = data.get("status", "idle")
            
            # Basic Stats Cards
            self._v_avail.configure(text=str(data.get("works", 0)))
            self._v_taken.configure(text=str(data.get("taken", 0)))
            self._v_rps.configure(text=str(data.get("rps", 0)))
            self._v_time.configure(text=f"{data.get('elapsed', 0)}s")

            # Dashboard Progress & Activity
            msg = data.get("message", "Ready.")
            self._activity_lbl.configure(text=msg, text_color=TEXT_PRIMARY)
            
            done = data.get("done", 0)
            total = data.get("total", 0)
            
            if s == "checking proxies":
                u_p = data.get("proxies_unique", 1)
                t_p = data.get("proxies_tested", 0)
                pct = (t_p / u_p) if u_p > 0 else 0
                self._pbar.set(pct)
                self._pbar.configure(progress_color=YELLOW)
                self._prog_val.configure(text=f"{t_p} / {u_p} ({pct*100:.1f}%)")
            elif s == "running":
                pct = (done / total) if total > 0 else 0
                self._pbar.set(pct)
                self._pbar.configure(progress_color=ACCENT)
                self._prog_val.configure(text=f"{done:,} / {total:,} ({pct*100:.1f}%)")
            elif s == "finished":
                self._pbar.set(1)
                self._pbar.configure(progress_color=GREEN)
                self._prog_val.configure(text="Complete!")
            else:
                self._pbar.set(0)
                self._prog_val.configure(text=f"0 / {total}")

            # Sidebar & Header Info
            eta_s = data.get("eta_seconds", 0)
            self._eta_lbl.configure(text=f"ETA: {str(timedelta(seconds=eta_s))}" if eta_s > 0 else "ETA: --:--:--")
            
            p_ok = data.get("proxies_ok", 0); p_tot = data.get("proxies_total", 0)
            self._proxy_lbl.configure(text=f"Proxies: {p_ok}/{p_tot} OK")
            
            color = GREEN if s == "running" else (ACCENT if s == "finished" else (YELLOW if s == "checking proxies" else (RED_C if s in ("stopped", "error") else TEXT_DIM)))
            self._status_lbl.configure(text=f"● {s.replace('_',' ').title()}", text_color=color)

            # Results & History
            h_data = data.get("history", [])
            for item in reversed(h_data): # Newest first in data, but we might want to track what we've seen
                hid = f"{item['user']}-{item['ts']}"
                if hid not in self._known_history_ids:
                    self._known_history_ids.add(hid)
                    self._add_row(self._att_list, item['user'], item['status'], item['ts'])
                    if len(self._att_list.winfo_children()) > 50:
                        self._att_list.winfo_children()[0].destroy()

            hits = data.get("hits", [])
            for h in hits:
                if h not in self._known_hits:
                    self._known_hits.add(h)
                    self._add_row(self._hit_list, h, "Available", datetime.now().strftime("%H:%M:%S"), True)

            # Button States
            if s in ("running", "checking proxies"):
                self._start_btn.configure(state="disabled"); self._stop_btn.configure(state="normal")
            else:
                self._start_btn.configure(state="normal"); self._stop_btn.configure(state="disabled")

        self.after(400, self._poll_status)

    def _add_row(self, parent, user, status, ts, is_hit=False):
        row = ctk.CTkFrame(parent, fg_color="#1e1e2e" if not is_hit else "#064e3b", corner_radius=6)
        row.pack(fill="x", pady=2, padx=2)
        
        color = GREEN if status == "Available" else (YELLOW if status == "Taken" else RED_C)
        ctk.CTkLabel(row, text=f"{ts}", font=("Consolas", 10), text_color=TEXT_DIM, width=60).pack(side="left", padx=5)
        ctk.CTkLabel(row, text=user, font=("Segoe UI", 11, "bold"), text_color=TEXT_PRIMARY, anchor="w").pack(side="left", expand=True, fill="x")
        ctk.CTkLabel(row, text=status, font=("Segoe UI", 10), text_color=color, width=70).pack(side="right", padx=5)

    # ─── LOG / UTIL ────────────────────────────────────────────────────────
    def _log_msg(self, m):
        ts = datetime.now().strftime("%H:%M:%S")
        self._log_box.configure(state="normal")
        self._log_box.insert("end", f"[{ts}] {m}\n")
        self._log_box.see("end"); self._log_box.configure(state="disabled")

    def _refresh_logs(self):
        self._log_box.configure(state="normal"); self._log_box.delete("0.0", "end")
        try:
            with open("logs/log.txt") as f: self._log_box.insert("0.0", "".join(f.readlines()[-200:]))
        except: self._log_box.insert("0.0", "(no logs yet)")
        self._log_box.configure(state="disabled")

    def _clear_logs(self):
        try:
            with open("logs/log.txt", "w") as f: f.write("")
            self._log_msg("🗑️ Log cleared."); self._refresh_logs()
        except: pass

    def _clear_history(self):
        try:
            api("POST", "/reset_history")
            for w in self._att_list.winfo_children(): w.destroy()
            self._known_history_ids.clear()
            self._log_msg("🧹 History cleared.")
        except: pass

    def _clear_results(self):
        for w in self._hit_list.winfo_children(): w.destroy()
        self._known_hits.clear()
        self._log_msg("🧹 Results cleared.")

    def _export_csv(self):
        try:
            hits = list(self._known_hits)
            if not hits: self._log_msg("⚠️ No hits to export."); return
            import csv
            path = "results/hits_export.csv"
            with open(path, "w", newline="") as f:
                w = csv.writer(f); w.writerow(["username"]); w.writerows([[h] for h in hits])
            self._log_msg(f"📁 Exported {len(hits)} hits → {path}")
        except Exception as e: self._log_msg(f"❌ Export error: {e}")

# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    os.makedirs("data", exist_ok=True); os.makedirs("logs", exist_ok=True); os.makedirs("results", exist_ok=True)
    App().mainloop()
