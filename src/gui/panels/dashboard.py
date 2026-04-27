"""
CloudChecker Pro — Dashboard Interface
The central command center of the application. Coordinates real-time telemetry, 
progress visualization, and live data feeds for scanning attempts and hits.
"""

import csv
import os
from datetime import datetime, timedelta
from tkinter import filedialog

import customtkinter as ctk

from src.gui.theme import theme, ACCENT, GREEN, RED_C, YELLOW
from src.gui.widgets import make_card, LiveFeed
from src.gui.translate import tr


class DashboardPanel(ctk.CTkFrame):
    """
    Main dashboard view.
    Orchestrates the visualization of engine metrics and provides 
    the primary user controls for the scanning lifecycle.
    """

    def __init__(self, master, api_call, log_msg, **kwargs):
        super().__init__(master, fg_color=theme.bg_dark, **kwargs)
        self._api = api_call
        self._log = log_msg
        
        # In-memory deduplication sets for the live feeds
        self._known_hits: set = set()
        self._known_history_ids: set = set()
        
        self._build()

    def _build(self):
        """Constructs the multi-row grid layout of the dashboard."""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1) # The Live Feed row is the primary vertical expander
        
        # ─── Row 0: Header & Connectivity Status ─────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", padx=30, pady=(24, 10))
        
        ctk.CTkLabel(hdr, text=tr.get("dash_header"), font=("Segoe UI", 26, "bold"), text_color=theme.text_primary).pack(side="left")
        
        # Real-time ETA and API heartbeat indicators
        self.eta_lbl = ctk.CTkLabel(hdr, text="ETA: --:--:--", font=("Segoe UI", 11), text_color=theme.text_dim, width=100, anchor="e")
        self.eta_lbl.pack(side="right", pady=(10, 0))
        
        self.api_lbl = ctk.CTkLabel(hdr, text="⬤ API: checking...", font=("Segoe UI", 10), text_color=YELLOW, width=120, anchor="e")
        self.api_lbl.pack(side="right", padx=16, pady=(10, 0))

        # ─── Row 1: Session Activity & Progress Label ────────────────────────
        prog_frame = ctk.CTkFrame(self, fg_color="transparent")
        prog_frame.grid(row=1, column=0, sticky="ew", padx=30, pady=(10, 0))
        
        self.activity_lbl = ctk.CTkLabel(prog_frame, text=tr.get("dash_ready"), font=("Segoe UI", 12), text_color=theme.text_primary, width=400, anchor="w")
        self.activity_lbl.pack(side="left")
        
        self.prog_val = ctk.CTkLabel(prog_frame, text="0 / 0 (0%)", font=("Segoe UI", 11), text_color=theme.text_dim, width=150, anchor="e")
        self.prog_val.pack(side="right")

        # ─── Row 2: Main Progress Bar ────────────────────────────────────────
        self.pbar = ctk.CTkProgressBar(self, height=12, fg_color=theme.border, progress_color=ACCENT)
        self.pbar.grid(row=2, column=0, sticky="ew", padx=30, pady=(8, 10))
        self.pbar.set(0)

        # ─── Row 3: Proxy Health Overview ────────────────────────────────────
        prox_health = ctk.CTkFrame(self, fg_color="transparent")
        prox_health.grid(row=3, column=0, sticky="ew", padx=30, pady=(0, 10))
        
        ctk.CTkLabel(prox_health, text=tr.get("dash_proxy_health"), font=("Segoe UI", 11, "bold"), text_color=theme.text_dim).pack(side="left")
        
        # Dynamic health counters
        self.v_p_active = ctk.CTkLabel(prox_health, text=f"{tr.get('dash_active')}: 0", font=("Segoe UI", 11), text_color=GREEN)
        self.v_p_active.pack(side="left", padx=15)
        self.v_p_jailed = ctk.CTkLabel(prox_health, text=f"{tr.get('dash_jailed')}: 0", font=("Segoe UI", 11), text_color=YELLOW)
        self.v_p_jailed.pack(side="left", padx=15)
        self.v_p_dead = ctk.CTkLabel(prox_health, text=f"{tr.get('dash_dead')}: 0", font=("Segoe UI", 11), text_color=RED_C)
        self.v_p_dead.pack(side="left", padx=15)

        # ─── Row 4: Key Performance Indicator (KPI) Cards ─────────────────────
        m = ctk.CTkFrame(self, fg_color="transparent")
        m.grid(row=4, column=0, sticky="ew", padx=24, pady=10)
        for i in range(4):
            m.grid_columnconfigure(i, weight=1, uniform="m")
        
        # Metrics: Available Hits, Taken Count, Engine Speed, and Elapsed Time
        c1, self.v_avail = make_card(m, tr.get("dash_available"), "0", GREEN)
        c2, self.v_taken = make_card(m, tr.get("dash_taken"), "0", RED_C)
        c3, self.v_rps   = make_card(m, tr.get("dash_rps"), "0", ACCENT)
        c4, self.v_time  = make_card(m, tr.get("dash_elapsed"), "0s", YELLOW)
        
        c1.grid(row=0, column=0, padx=6, pady=5, sticky="nsew")
        c2.grid(row=0, column=1, padx=6, pady=5, sticky="nsew")
        c3.grid(row=0, column=2, padx=6, pady=5, sticky="nsew")
        c4.grid(row=0, column=3, padx=6, pady=5, sticky="nsew")

        # ─── Row 5: Asynchronous Data Feeds ──────────────────────────────────
        res = ctk.CTkFrame(self, fg_color="transparent")
        res.grid(row=5, column=0, sticky="nsew", padx=30, pady=(10, 20))
        res.grid_columnconfigure(0, weight=3) # Left feed takes more space for detail
        res.grid_columnconfigure(1, weight=2) # Right feed for quick hit viewing
        res.grid_rowconfigure(0, weight=1)

        # ── Left Feed: Real-time Scanning Attempts
        att_f = ctk.CTkFrame(res, fg_color=theme.bg_card, corner_radius=14, border_width=1, border_color=theme.border)
        att_f.grid(row=0, column=0, padx=(0, 10), sticky="nsew")
        
        hdr_att = ctk.CTkFrame(att_f, fg_color="transparent")
        hdr_att.pack(fill="x", padx=10)
        ctk.CTkLabel(hdr_att, text=tr.get("dash_live_attempts"), font=("Segoe UI", 13, "bold"), text_color=ACCENT).pack(side="left", pady=10)
        ctk.CTkButton(hdr_att, text="Clear", width=40, height=22, font=("Segoe UI", 10), fg_color=theme.border, command=self._clear_history).pack(side="right")

        self.att_feed = LiveFeed(att_f, maxlines=150, height=200)
        self.att_feed.pack(fill="both", expand=True, padx=5, pady=(0, 5))

        # ── Right Feed: High-Value Available Hits
        hit_f = ctk.CTkFrame(res, fg_color=theme.bg_card, corner_radius=14, border_width=1, border_color=theme.border)
        hit_f.grid(row=0, column=1, sticky="nsew")
        
        hdr_hit = ctk.CTkFrame(hit_f, fg_color="transparent")
        hdr_hit.pack(fill="x", padx=10)
        ctk.CTkLabel(hdr_hit, text=tr.get("dash_available_hits"), font=("Segoe UI", 13, "bold"), text_color=GREEN).pack(side="left", pady=10)
        ctk.CTkButton(hdr_hit, text="CSV", width=40, height=22, font=("Segoe UI", 10), fg_color=theme.border, command=self._export_csv).pack(side="right", padx=2)
        ctk.CTkButton(hdr_hit, text="Clr", width=35, height=22, font=("Segoe UI", 10), fg_color=theme.border, command=self._clear_results).pack(side="right")

        self.hit_feed = LiveFeed(hit_f, maxlines=500, height=200)
        self.hit_feed.pack(fill="both", expand=True, padx=5, pady=(0, 5))

        # ─── Row 6: Master Controls (Start/Stop/Reset) ───────────────────────
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.grid(row=6, column=0, sticky="ew", padx=30, pady=(0, 24))
        
        self.start_btn = ctk.CTkButton(
            btns, text=tr.get("dash_btn_start"), font=("Segoe UI", 14, "bold"),
            fg_color=GREEN, hover_color="#16a34a", height=50,
        )
        self.start_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))
        
        self.stop_btn = ctk.CTkButton(
            btns, text=tr.get("dash_btn_stop"), font=("Segoe UI", 14, "bold"),
            fg_color=RED_C, hover_color="#b91c1c", height=50, state="disabled",
        )
        self.stop_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))

        self.clear_prog_btn = ctk.CTkButton(
            btns, text=tr.get("dash_btn_reset"), font=("Segoe UI", 12, "bold"),
            fg_color=theme.border, hover_color=theme.bg_card, text_color=theme.text_dim,
            height=50, border_width=1, border_color=theme.border
        )
        self.clear_prog_btn.pack(side="left", expand=True, fill="x")

    # ─── Data Visualization Updates ────────────────────────────────────────

    def add_attempt(self, user: str, status: str, ts: str, proxy: str = "-", ua: str = "-"):
        """
        Appends a new scan result to the live history feed.
        Implicitly deduplicates across polling cycles via _known_history_ids.
        """
        hid = f"{user}-{ts}"
        if hid in self._known_history_ids: return
        self._known_history_ids.add(hid)
        
        # Semantic status indicators
        color_tag = "●" if status == "Available" else ("○" if status == "Taken" else "◌")
        
        # User-Agent string normalization for compact viewing
        ua_short = ua.split(" ")[-1] if " " in ua else ua
        if "Chrome" in ua: ua_short = "Chrome/" + ua.split("Chrome/")[1].split(" ")[0]
        elif "Firefox" in ua: ua_short = "Firefox/" + ua.split("Firefox/")[1].split(" ")[0]

        line = f"  {ts}  {color_tag} {user:15s} {status:14s} | {proxy:22s} | {ua_short}"
        self.att_feed.append_line(line)

    def add_hit(self, name: str):
        """Adds a discovered available username to the results feed and local cache."""
        if name in self._known_hits: return
        self._known_hits.add(name)
        ts = datetime.now().strftime("%H:%M:%S")
        self.hit_feed.append_line(f"  {ts}  💎 {name}")

    # ─── Interface Actions ──────────────────────────────────────────────────

    def _clear_history(self):
        """Issues a reset command to the server and purges the local UI feed."""
        self._api("POST", "/reset_history")
        self.att_feed.clear()
        self._known_history_ids.clear()
        self._log("🧹 Scanning history cleared from UI and Server.")

    def _clear_results(self):
        """Purges discovery feed results locally."""
        self.hit_feed.clear()
        self._known_hits.clear()
        self._log("🧹 Hit results cleared.")

    def _export_csv(self):
        """Exports currently discovered hits to a CSV file through a standard Save Dialog."""
        hits = list(self._known_hits)
        if not hits:
            self._log("⚠️ Export cancelled: No hits available.")
            return
            
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile="CloudChecker_Hits_Export.csv",
        )
        if not path: return
        
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["username"])
                w.writerows([[h] for h in hits])
            self._log(f"📁 Successfully exported {len(hits)} names to: {os.path.basename(path)}")
        except OSError as e:
            self._log(f"❌ Critical Export Error: {e}")
