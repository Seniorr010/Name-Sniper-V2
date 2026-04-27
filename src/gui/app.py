"""
CloudChecker Pro — Graphical User Interface Engine
A high-performance CustomTkinter application that manages the presentation layer, 
real-time telemetry polling, and localized component synchronization.
"""

import os
import threading
from datetime import datetime, timedelta

import customtkinter as ctk
import requests

from src.config import load_config, get_api_key
from src.gui.theme import theme, ACCENT, GREEN, RED_C, YELLOW
from src.gui.panels.dashboard import DashboardPanel
from src.gui.panels.settings import SettingsPanel
from src.gui.panels.logs import LogsPanel
from src.gui.panels.wordlist import WordlistPanel
from src.gui.panels.proxy import ProxyPanel
from src.gui.panels.tokens import TokensPanel
from src.gui.translate import tr

# Local API endpoint for the Flask coordination server
API_BASE = "http://127.0.0.1:5000"


def _send_notification(title: str, message: str):
    """
    Dispatches a native OS desktop notification.
    Uses 'plyer' for cross-platform support with a graceful fallback if unavailable.
    """
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message,
            app_name="CloudChecker Pro",
            timeout=5,
        )
    except Exception:
        # Notifications are non-critical functionality; ignore failures
        pass


def api(method: str, path: str, **kw):
    """
    Centralized API client for all GUI-to-Server communication.
    Automatically injects the secure X-API-Key and handles serialization.
    """
    try:
        headers = kw.pop("headers", {})
        headers["X-API-Key"] = get_api_key()
        r = requests.request(method, API_BASE + path, timeout=30, headers=headers, **kw)
        return r.json()
    except (requests.RequestException, ValueError):
        # Failures return None to allow components to handle 'offline' states
        return None


class App(ctk.CTk):
    """
    The main application controller.
    Responsible for window lifecycle, sidebar navigation, and telemetry orchestration.
    """

    def __init__(self):
        super().__init__()
        self.title("CloudChecker Pro v3.0")
        self.geometry("1100x700")
        self.minsize(950, 600)
        self.configure(fg_color=theme.bg_dark)

        # Standardizing on a premium dark aesthetic
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # Configuration & Localization Bootstrapping
        self._cfg = load_config()
        tr.set_lang(self._cfg.get("language", "az"))
        self._prev_hit_count = 0

        # UI Architecture Blocks
        self._build_sidebar()
        self._build_content()
        self._show_panel("dashboard")

        # Global Keyboard Shortcuts
        self.bind_all("<Control-r>", lambda e: self._start_scan()) # Start Scan
        self.bind_all("<Control-q>", lambda e: self._stop_scan())  # Stop Scan

        # Start the telemetry heart-beat
        self.after(800, self._poll_status)

    # ─── Sidebar Navigation Logic ───────────────────────────────────────────

    def _build_sidebar(self):
        """Constructs the primary navigation drawer and system status indicators."""
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sb = ctk.CTkFrame(self, width=220, fg_color=theme.bg_sidebar, corner_radius=0)
        sb.grid(row=0, column=0, sticky="nsew")
        sb.grid_propagate(False)

        # Branding Header
        logo_f = ctk.CTkFrame(sb, fg_color="transparent")
        logo_f.pack(fill="x", pady=(28, 10), padx=18)
        ctk.CTkLabel(logo_f, text="⚡ Cloud", font=("Segoe UI", 20, "bold"), text_color=ACCENT, anchor="w").pack(fill="x")
        ctk.CTkLabel(logo_f, text="Pro Checker", font=("Segoe UI", 18, "bold"), text_color=theme.text_primary, anchor="w").pack(fill="x")

        # Real-time scan preview (Consolas font for fixed-width alignment)
        self._last_name_lbl = ctk.CTkLabel(sb, text="Checking: ---", font=("Consolas", 11), text_color=theme.text_dim)
        self._last_name_lbl.pack(fill="x", pady=(10, 0), padx=20)

        ctk.CTkFrame(sb, height=1, fg_color=theme.border).pack(fill="x", padx=16, pady=14)

        # Navigation Menu Items
        nav = [
            (f"🏠  {tr.get('nav_dashboard')}", "dashboard"),
            (f"📋  {tr.get('nav_wordlist')}",  "wordlist"),
            (f"🔀  {tr.get('nav_proxy')}",   "proxy"),
            (f"🔑  {tr.get('nav_tokens')}",  "tokens"),
            (f"⚙️   {tr.get('nav_settings')}",  "settings"),
            (f"📝  {tr.get('nav_logs')}",      "logs")
        ]
        self._nav_btns = {}
        for text, key in nav:
            btn = ctk.CTkButton(
                sb, text=text, anchor="w", fg_color="transparent",
                hover_color=theme.hover, height=44, corner_radius=10,
                command=lambda k=key: self._show_panel(k),
            )
            btn.pack(fill="x", padx=12, pady=2)
            self._nav_btns[key] = btn

        ctk.CTkFrame(sb, fg_color="transparent").pack(expand=True)
        
        # Sidebar Status Indicators
        self._proxy_lbl = ctk.CTkLabel(sb, text="Proxies: 0/0 OK", font=("Segoe UI", 10), text_color=theme.text_dim)
        self._proxy_lbl.pack(pady=(10, 0))
        self._status_lbl = ctk.CTkLabel(sb, text="● Idle", font=("Segoe UI", 11, "bold"), text_color=theme.text_dim)
        self._status_lbl.pack(pady=(5, 30))

    # ─── Panel Management ───────────────────────────────────────────────────

    def _build_content(self):
        """Initializes all individual UI panels and registers them in the navigator."""
        self._content = ctk.CTkFrame(self, fg_color=theme.bg_dark, corner_radius=0)
        self._content.grid(row=0, column=1, sticky="nsew")
        self._content.grid_columnconfigure(0, weight=1)
        self._content.grid_rowconfigure(0, weight=1)

        self._dashboard = DashboardPanel(self._content, api, self._log_msg)
        self._wordlist  = WordlistPanel(self._content, self._cfg, api, self._log_msg)
        self._proxy     = ProxyPanel(self._content, api, self._log_msg)
        self._tokens    = TokensPanel(self._content, api, self._log_msg)
        self._settings  = SettingsPanel(self._content, self._cfg, api, self._log_msg, self._on_theme_change, self._on_language_change)
        self._logs      = LogsPanel(self._content, self._log_msg)

        # Connect Dashboard actions back to the App controller
        self._dashboard.start_btn.configure(command=self._start_scan)
        self._dashboard.stop_btn.configure(command=self._stop_scan)
        self._dashboard.clear_prog_btn.configure(command=self._reset_progress)

        self._panels = {
            "dashboard": self._dashboard,
            "wordlist":  self._wordlist,
            "proxy":     self._proxy,
            "tokens":    self._tokens,
            "settings":  self._settings,
            "logs":      self._logs,
        }

    def _show_panel(self, key):
        """Switches the visible panel and updates sidebar button styling."""
        for p in self._panels.values():
            p.grid_remove()
        
        self._panels[key].grid(row=0, column=0, sticky="nsew")
        
        # Highlight the active navigation button
        for k, b in self._nav_btns.items():
            b.configure(
                fg_color=theme.hover if k == key else "transparent",
                text_color=ACCENT if k == key else theme.text_primary,
            )
        
        # Trigger contextual refreshes for data-heavy panels
        if key == "wordlist":
            self._wordlist.refresh_list()
        elif key == "proxy":
            self._proxy.refresh_data()

    def _on_theme_change(self, new_theme: str):
        """Propagates color theme changes across the window and all children."""
        theme.set_mode(new_theme)
        self.configure(fg_color=theme.bg_dark)
        self._log_msg(f"✅ Theme switched to {new_theme.title()}")

    def _on_language_change(self, lang_code: str):
        """Re-translates global navigation elements when language setting toggles."""
        tr.set_lang(lang_code)
        nav_keys = ["nav_dashboard", "nav_wordlist", "nav_proxy", "nav_tokens", "nav_settings", "nav_logs"]
        panel_ids = ["dashboard", "wordlist", "proxy", "tokens", "settings", "logs"]
        icons = ["🏠", "📋", "🔀", "🔑", "⚙️", "📝"]

        for i, key in enumerate(panel_ids):
            if key in self._nav_btns:
                translated_text = f"{icons[i]}  {tr.get(nav_keys[i])}"
                self._nav_btns[key].configure(text=translated_text)
        
        self._log_msg(f"✅ Language updated to: {lang_code.upper()}")

    # ─── Orchestration Actions ──────────────────────────────────────────────

    def _start_scan(self):
        """Validates settings and signals the backend server to begin scanning."""
        new_cfg = self._settings.save()
        if not new_cfg: return
        self._cfg = new_cfg
        
        res = api("POST", "/start", json=self._cfg)
        if res and res.get("ok"):
            self._dashboard.start_btn.configure(state="disabled")
            self._dashboard.stop_btn.configure(state="normal")
            self._status_lbl.configure(text="● Running", text_color=GREEN)
            self._log_msg("🚀 Scanning sequence initialized.")
        elif res and res.get("error"):
            self._log_msg(f"⚠️ Start Failed: {res['error']}")
        else:
            self._log_msg("❌ Communication Error: Backend server is unreachable.")

    def _stop_scan(self):
        """Issues a termination signal to the backend engine."""
        res = api("POST", "/stop")
        self._dashboard.start_btn.configure(state="normal")
        self._dashboard.stop_btn.configure(state="disabled")
        self._dashboard.clear_prog_btn.configure(state="normal")
        self._status_lbl.configure(text="● Stopped", text_color=RED_C)
        if res: self._log_msg("■ Scanning sequence halted.")

    def _reset_progress(self):
        """Deletes persistence files to allow for a full wordlist re-check."""
        from tkinter import messagebox
        if not messagebox.askyesno("Reset Progress", tr.get("msg_reset_confirm") or "Clear all scan progress?"):
            return
        
        res = api("GET", "/clear_progress")
        if res and res.get("status") == "ok":
            self._log_msg("🔄 Checked-list database has been cleared.")
        else:
            self._log_msg("⚠️ Reset failed via API.")

    # ─── Telemetry Polling Loop ──────────────────────────────────────────────

    def _poll_status(self):
        """Entry point for the async telemetry fetcher."""
        threading.Thread(target=self._fetch_status, daemon=True).start()

    def _fetch_status(self):
        """Requests real-time metrics from the server on a background thread."""
        data = api("GET", "/status")
        # Schedule the UI update back on the main thread
        self.after(0, self._apply_status, data)

    def _apply_status(self, data: dict | None):
        """Synchronizes GUI widgets with the latest telemetry payload."""
        db = self._dashboard

        if data is None:
            # Handle Backend Offline state
            db.api_lbl.configure(text="⬤ API: offline", text_color=RED_C)
            db.activity_lbl.configure(text="Server disconnected.", text_color=RED_C)
        else:
            db.api_lbl.configure(text="⬤ API: online", text_color=GREEN)
            s = data.get("status", "idle")

            # ── Dashboard Statistics ─────
            db.v_avail.configure(text=str(data.get("works", 0)))
            db.v_taken.configure(text=str(data.get("taken", 0)))
            db.v_rps.configure(text=str(data.get("rps", 0)))
            db.v_time.configure(text=f"{data.get('elapsed', 0)}s")
            db.activity_lbl.configure(text=data.get("message", "Ready."), text_color=theme.text_primary)

            # ── Proxy Health ─────
            tel = data.get("telemetry", {})
            db.v_p_active.configure(text=f"Active: {tel.get('active', 0)}")
            db.v_p_jailed.configure(text=f"Jailed: {tel.get('jailed', 0)}")
            db.v_p_dead.configure(text=f"Dead: {tel.get('dead', 0)}")

            # ── Progress Visualization ─────
            done, total = data.get("done", 0), data.get("total", 0)
            if s == "checking proxies":
                u_p, t_p = data.get("proxies_unique", 1), data.get("proxies_tested", 0)
                pct = (t_p / u_p) if u_p > 0 else 0
                db.pbar.set(pct)
                db.pbar.configure(progress_color=YELLOW)
                db.prog_val.configure(text=f"{t_p} / {u_p} ({pct*100:.1f}%)")
            elif s == "running":
                pct = (done / total) if total > 0 else 0
                db.pbar.set(pct)
                db.pbar.configure(progress_color=ACCENT)
                db.prog_val.configure(text=f"{done:,} / {total:,} ({pct*100:.1f}%)")
            elif s == "finished":
                db.pbar.set(1); db.pbar.configure(progress_color=GREEN)
                db.prog_val.configure(text="Complete!")
            else:
                db.pbar.set(0); db.prog_val.configure(text=f"0 / {total}")

            # ── Status Summaries ─────
            eta_s = data.get("eta_seconds", 0)
            db.eta_lbl.configure(text=f"ETA: {str(timedelta(seconds=eta_s))}" if eta_s > 0 else "ETA: --:--:--")
            self._proxy_lbl.configure(text=f"Proxies: {data.get('proxies_ok', 0)}/{data.get('proxies_total', 0)} OK")
            
            # Update sidebar dot color based on state
            color = GREEN if s == "running" else (ACCENT if s == "finished" else (YELLOW if s == "checking proxies" else (RED_C if s in ("stopped", "error") else theme.text_dim)))
            self._status_lbl.configure(text=f"● {s.replace('_', ' ').title()}", text_color=color)

            # ── Data Feeds ─────
            for item in reversed(data.get("history", [])):
                db.add_attempt(item["user"], item["status"], item["ts"], item.get("proxy", "-"), item.get("ua", "-"))

            hits = data.get("hits", [])
            for h in hits: db.add_hit(h)

            # ── Desktop Notifications ─────
            new_hit_count = len(hits)
            if (self._cfg or {}).get("notifications") and new_hit_count > self._prev_hit_count:
                new_names = hits[self._prev_hit_count:]
                if new_names:
                    _send_notification("💎 Username Available!", f"Secured: {', '.join(new_names[-3:])}")
            self._prev_hit_count = new_hit_count

            # ── Dynamic Control Refreshes ─────
            new_state = "disabled" if s in ("running", "checking proxies") else "normal"
            opp_state = "normal" if new_state == "disabled" else "disabled"
            
            if db.start_btn.cget("state") != new_state:
                db.start_btn.configure(state=new_state)
            if db.stop_btn.cget("state") != opp_state:
                db.stop_btn.configure(state=opp_state)

            if self._proxy.winfo_viewable() and s in ("running", "checking proxies"):
                self._proxy.refresh_data()

        # Dynamic loop pacing: faster when active, slower when idle
        interval = 1000 if (data and data.get("status") in ("running", "checking proxies")) else 2000
        self.after(interval, self._poll_status)

    def _log_msg(self, m: str):
        """Unified logging bridge for all UI panels."""
        ts = datetime.now().strftime("%H:%M:%S")
        self._logs.log_box.configure(state="normal")
        self._logs.log_box.insert("end", f"[{ts}] {m}\n")
        self._logs.log_box.see("end")
        self._logs.log_box.configure(state="disabled")


def run_gui():
    from src.config import get_project_root
    root = get_project_root()
    (root / "data").mkdir(exist_ok=True)
    (root / "logs").mkdir(exist_ok=True)
    (root / "results").mkdir(exist_ok=True)
    App().mainloop()


if __name__ == "__main__":
    run_gui()
