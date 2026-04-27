"""
CloudChecker Pro — Wordlist & Generation Management
Provides a comprehensive UI for defining username search parameters, 
triggering list discovery, and monitoring the status of individual candidates.
"""

import customtkinter as ctk
from src.gui.theme import theme, ACCENT, GREEN, RED_C
from src.config import get_project_root
from src.gui.widgets.table import StyledTable
from src.gui.translate import tr


class WordlistPanel(ctk.CTkFrame):
    """
    Wordlist management interface.
    Controls the generation logic (character sets, length) and displays 
    a high-performance table of scanning candidates.
    """

    def __init__(self, master, cfg: dict, api_call, log_msg, **kwargs):
        super().__init__(master, fg_color=theme.bg_dark, **kwargs)
        self._cfg = cfg
        self._api = api_call
        self._log = log_msg
        
        # Configure layout weights for responsive resizing
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        self._build()
        self.refresh_list()

    def _build(self):
        """Constructs the Wordlist UI, grouping generation rules and status tracking."""
        
        # ─── Page Header ─────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", padx=30, pady=(24, 10))
        ctk.CTkLabel(hdr, text=tr.get("word_header"), font=("Segoe UI", 26, "bold"), text_color=theme.text_primary).pack(side="left")

        # Main Layout Container
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(1, weight=1)

        # ─── Group 1: Username Generation Rules ──────────────────────────────
        gen_grp = ctk.CTkFrame(self.container, fg_color=theme.bg_card, corner_radius=12, border_width=1, border_color=theme.border)
        gen_grp.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        
        ctk.CTkLabel(gen_grp, text=tr.get("word_gen_rules"), font=("Segoe UI", 12, "bold"), text_color=ACCENT).pack(anchor="w", padx=15, pady=(12, 5))
        
        # Character Set Selection (Checkbox Grid)
        gf = ctk.CTkFrame(gen_grp, fg_color="transparent")
        gf.pack(fill="x", padx=10, pady=5)
        
        self.g_letters = self._add_check(gf, tr.get("word_letters"), self._cfg.get("gen_use_letters", True), 0, 0)
        self.g_digits  = self._add_check(gf, tr.get("word_digits"), self._cfg.get("gen_use_digits", True), 0, 1)
        self.g_dot     = self._add_check(gf, tr.get("word_dot"), self._cfg.get("gen_use_dot", False), 1, 0)
        self.g_under   = self._add_check(gf, tr.get("word_underscore"), self._cfg.get("gen_use_underscore", False), 1, 1)

        # Numerical Constraints & Persistence Controls
        lr_f = ctk.CTkFrame(gen_grp, fg_color="transparent")
        lr_f.pack(fill="x", padx=15, pady=(5, 15))
        
        ctk.CTkLabel(lr_f, text=tr.get("word_length"), font=("Segoe UI", 11), text_color=theme.text_dim).pack(side="left", padx=(5, 10))
        self.g_len = ctk.CTkEntry(lr_f, fg_color=theme.bg_input, border_width=1, border_color=theme.border, height=32, width=80)
        self.g_len.pack(side="left", padx=(0, 20))
        self.g_len.insert(0, str(self._cfg.get("username_length", 4)))

        ctk.CTkLabel(lr_f, text=tr.get("word_custom"), font=("Segoe UI", 11), text_color=theme.text_dim).pack(side="left", padx=(5, 10))
        self.g_custom = ctk.CTkEntry(lr_f, fg_color=theme.bg_input, border_width=1, border_color=theme.border, height=32)
        self.g_custom.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.g_custom.insert(0, self._cfg.get("gen_custom_chars", ""))
        
        self.regen_btn = ctk.CTkButton(
            lr_f, text=tr.get("word_btn_regen"), font=("Segoe UI", 11, "bold"),
            fg_color=ACCENT, text_color="#000", height=32, command=self.regenerate
        )
        self.regen_btn.pack(side="right")

        # ─── Group 2: Wordlist Status (Live Tracking Table) ──────────────────
        list_grp = ctk.CTkFrame(self.container, fg_color="transparent")
        list_grp.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        list_grp.grid_rowconfigure(1, weight=1)
        list_grp.grid_columnconfigure(0, weight=1)

        # Table Header & Counter
        l_hdr = ctk.CTkFrame(list_grp, fg_color="transparent")
        l_hdr.grid(row=0, column=0, sticky="ew", padx=15, pady=(10, 5))
        ctk.CTkLabel(l_hdr, text=tr.get("word_status_header"), font=("Segoe UI", 12, "bold"), text_color=theme.text_primary).pack(side="left")
        self.stats_lbl = ctk.CTkLabel(l_hdr, text="Total: 0", font=("Segoe UI", 11), text_color=theme.text_dim)
        self.stats_lbl.pack(side="right")

        # High-performance StyledTable for 1000+ candidate rows
        self.table = StyledTable(
            list_grp, 
            columns=["STATUS", "USERNAME"],
            column_widths=[150, 450]
        )
        self.table.grid(row=1, column=0, sticky="nsew", padx=5, pady=(0, 15))

        # Define status-specific row highlighting
        self.table.tag_configure("pending",   foreground=theme.text_dim)
        self.table.tag_configure("available", foreground=GREEN)
        self.table.tag_configure("taken",     foreground=RED_C)

    def _add_check(self, parent, text: str, default: bool, r: int, c: int):
        """Helper to create stylized checkboxes with consistent branding."""
        cb = ctk.CTkCheckBox(parent, text=text, font=("Segoe UI", 11), checkbox_width=18, checkbox_height=18)
        cb.grid(row=r, column=c, sticky="w", padx=15, pady=5)
        if default: cb.select()
        return cb

    def refresh_list(self):
        """
        Polls the backend API for current wordlist names and statuses.
        Updates the UI table with the first 1000 items (truncated for UI performance).
        """
        res = self._api("GET", "/wordlist/status?limit=1000")
        if not res: return
        
        self.table.clear()
        names = res.get("names", [])
        total = res.get("total", 0)
        self.stats_lbl.configure(text=f"Total Candidates: {total:,} (Showing first 1000)")
        
        # Populate table with prioritized tags for status coloring
        for item in names:
            name = item["name"]
            st = item["status"]
            self.table.insert(values=(st.upper(), name), tags=(st,))

    def regenerate(self):
        """
        Synchronizes UI rules with the server configuration and triggers 
        a full wordlist regeneration on the engine.
        """
        # Collect values from entries and checkboxes
        gen_cfg = {
            "username_length":    int(self.g_len.get() or 4),
            "gen_use_letters":    bool(self.g_letters.get()),
            "gen_use_digits":     bool(self.g_digits.get()),
            "gen_use_dot":        bool(self.g_dot.get()),
            "gen_use_underscore": bool(self.g_under.get()),
            "gen_custom_chars":   self.g_custom.get().strip()
        }
        
        # Push updated config to server-side persistence
        self._cfg.update(gen_cfg)
        self._api("POST", "/config", json=gen_cfg)
        
        # Invoke generation signal
        res = self._api("POST", "/wordlist/regenerate")
        if res and res.get("ok"):
            self._log("✅ Wordlist context updated and regenerated.")
            self.refresh_list()
        else:
            err = res.get("error", "Unknown error") if res else "Server connection fail"
            self._log(f"⚠️ Regeneration Aborted: {err}")

