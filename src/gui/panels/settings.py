"""
CloudChecker Pro — Settings & Configuration Panel
Provides a centralized interface for tuning engine performance, 
managing identity providers (webhooks/tokens), and persisting session profiles.
"""

import customtkinter as ctk
from src.gui.theme import theme, ACCENT
from src.config import get_project_root, save_config
from src.gui.translate import tr


class SettingsPanel(ctk.CTkFrame):
    """
    Main Global Settings view.
    Orchestrates the visualization and persistence of all application parameters.
    Supports dynamic profiling for rapid switching between different scanning scenarios.
    """

    def __init__(self, master, cfg: dict, api_call, log_msg, on_theme_change, on_language_change, **kwargs):
        super().__init__(master, fg_color=theme.bg_dark, **kwargs)
        self._cfg = cfg
        self._api = api_call
        self._log = log_msg
        self._on_theme_change = on_theme_change
        self._on_lang_change = on_language_change
        
        self.grid_columnconfigure(0, weight=1)
        self._build()
        self._load_profile_list()

    def _build(self):
        """Constructs the scrollable settings hierarchy."""
        
        # ─── Page Header ─────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", padx=30, pady=(24, 10))
        ctk.CTkLabel(hdr, text=tr.get("set_header"), font=("Segoe UI", 26, "bold"), text_color=theme.text_primary).pack(side="left")

        # Main Scrollable Frame for overflow support on smaller screens
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=theme.bg_dark)
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        self.grid_rowconfigure(1, weight=1)
        self.scroll.grid_columnconfigure(0, weight=1)

        # ─── Group 1: Scanner & Performance ──────────────────────────────────
        scan_grp = self._add_group(tr.get("set_scan_perf"))
        
        # Grid-based field layout for a clean, aligned aesthetic
        f = ctk.CTkFrame(scan_grp, fg_color="transparent")
        f.pack(fill="x", padx=10, pady=10)
        f.grid_columnconfigure((0, 2), weight=1)

        # Primary engine constraints
        self.s_conc = self._add_field(f, tr.get("set_concurrent"), self._cfg.get("max_concurrent", 50), 0, 0, desc=tr.get("desc_concurrent"))
        self.s_tmo  = self._add_field(f, tr.get("set_timeout"), self._cfg.get("timeout", 10), 0, 2, desc=tr.get("desc_timeout"))
        self.s_dly  = self._add_field(f, tr.get("set_delay"), self._cfg.get("rate_limit_delay", 0.1), 1, 0, desc=tr.get("desc_delay"))

        # ─── Group 2: System & External Identity ─────────────────────────────
        sys_grp = self._add_group(tr.get("set_sys_app"))
        self.s_web = self._add_field(sys_grp, tr.get("set_webhook"), self._cfg.get("webhook", ""), full_width=True)
        self.s_tok = self._add_field(sys_grp, tr.get("set_token"), self._cfg.get("claim_token", ""), full_width=True, desc=tr.get("desc_token"))
        
        # Binary Toggles
        self.s_ac = self._add_check(sys_grp, tr.get("set_autoclaim"), self._cfg.get("auto_claim", False))
        self.s_notif = self._add_check(sys_grp, tr.get("set_notif"), self._cfg.get("notifications", True))

        # ─── Group 3: Configuration Profiles ────────────────────────────────
        prof_grp = self._add_group(tr.get("set_profiles"))
        
        # Creation Path
        s_row = ctk.CTkFrame(prof_grp, fg_color="transparent")
        s_row.pack(fill="x", padx=15, pady=5)
        self.p_name = ctk.CTkEntry(s_row, placeholder_text=f"{tr.get('nav_wordlist')}...", fg_color=theme.bg_input)
        self.p_name.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ctk.CTkButton(s_row, text="SAVE AS", width=80, fg_color=ACCENT, text_color="#000", command=self.save_as_profile).pack(side="right")

        # Loading Path
        l_row = ctk.CTkFrame(prof_grp, fg_color="transparent")
        l_row.pack(fill="x", padx=15, pady=(5, 15))
        self.p_list = ctk.CTkOptionMenu(l_row, values=["No Profiles Found"], fg_color=theme.bg_input, button_color=theme.border)
        self.p_list.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ctk.CTkButton(l_row, text="LOAD", width=80, command=self.load_named_profile).pack(side="right")

        # ─── Static Footer: Localization, Theme, and Master Save ──────────────
        footer = ctk.CTkFrame(self.scroll, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=20)
        
        ctk.CTkLabel(footer, text=tr.get("set_language"), font=("Segoe UI", 12)).pack(side="left", padx=5)
        self.s_lang = ctk.CTkOptionMenu(
            footer, values=["az", "tr", "en"], width=80,
            fg_color=theme.bg_input, button_color=theme.border,
            command=self._change_lang
        )
        self.s_lang.pack(side="left", padx=5)
        self.s_lang.set(self._cfg.get("language", "az"))

        ctk.CTkLabel(footer, text=tr.get("set_theme"), font=("Segoe UI", 12)).pack(side="left", padx=(15, 5))
        self.s_theme = ctk.CTkOptionMenu(
            footer, values=["Dark", "Light"], width=100,
            fg_color=theme.bg_input, button_color=theme.border,
            command=self._change_theme
        )
        self.s_theme.pack(side="left", padx=5)
        self.s_theme.set(self._cfg.get("theme", "Dark"))

        self.save_btn = ctk.CTkButton(
            footer, text=tr.get("set_btn_save"), font=("Segoe UI", 13, "bold"),
            fg_color=ACCENT, text_color="#000",
            height=40, command=self.save
        )
        self.save_btn.pack(side="right", fill="x", expand=True, padx=(20, 0))

    # ─── UI Factory Helpers ───────────────────────────────────────────────

    def _add_group(self, title: str):
        """Creates a stylized 'card' group for categorical settings."""
        grp = ctk.CTkFrame(self.scroll, fg_color=theme.bg_card, corner_radius=12, border_width=1, border_color=theme.border)
        grp.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(grp, text=title, font=("Segoe UI", 12, "bold"), text_color=ACCENT).pack(anchor="w", padx=15, pady=(12, 5))
        return grp

    def _add_field(self, parent, label: str, default, r: int = 0, c: int = 0, full_width=False, desc=None):
        """Generates a labeled entry field with support for tooltips/descriptions."""
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        if full_width: cell.pack(fill="x", padx=20, pady=5)
        else: cell.grid(row=r, column=c, sticky="ew", padx=10, pady=2)
        
        lbl = ctk.CTkLabel(cell, text=label, font=("Segoe UI", 11), text_color=theme.text_primary)
        lbl.pack(anchor="w", padx=2)
        
        e = ctk.CTkEntry(cell, fg_color=theme.bg_input, border_width=1, border_color=theme.border, height=32, width=150)
        e.pack(fill="x", pady=(2, 2))
        e.insert(0, str(default if default is not None else ""))

        if desc:
            d_lbl = ctk.CTkLabel(cell, text=desc, font=("Segoe UI", 9), text_color=theme.text_dim, wraplength=200 if not full_width else 600, justify="left")
            d_lbl.pack(anchor="w", padx=4, pady=(0, 8))
        return e

    def _add_check(self, parent, text: str, default: bool, r: int = None, c: int = None):
        """Helper to create branded checkboxes."""
        cb = ctk.CTkCheckBox(parent, text=text, font=("Segoe UI", 11), checkbox_width=18, checkbox_height=18)
        if r is not None: cb.grid(row=r, column=c, sticky="w", padx=15, pady=8)
        else: cb.pack(anchor="w", padx=15, pady=8)
        if default: cb.select()
        return cb

    # ─── Event Orchestration ─────────────────────────────────────────────

    def _change_theme(self, t):
        """Propagates visual theme changes to the CTK coordinator."""
        ctk.set_appearance_mode(t.lower())
        self._on_theme_change(t)

    def _change_lang(self, l):
        """Triggers a global UI re-translation through the App coordinator."""
        self._on_lang_change(l)

    def _load_profile_list(self):
        """Refreshes the OptionMenu with available profiles from the server."""
        res = self._api("GET", "/profiles")
        if res and isinstance(res, list):
            if res: self.p_list.configure(values=res)
            else: self.p_list.configure(values=["No Profiles Found"])

    def save_as_profile(self):
        """Captures current settings and persists them under a named profile."""
        name = self.p_name.get().strip()
        if not name:
            self._log("⚠️ Profile name required.")
            return
        
        cfg = self.get_current_cfg()
        res = self._api("POST", "/profiles/save", json={"name": name, "cfg": cfg})
        if res:
            self._log(f"✅ Profile '{name}' persisted.")
            self._load_profile_list()
            self.p_name.delete(0, "end")
        else:
            self._log("⚠️ Server Error: Could not save profile.")

    def load_named_profile(self):
        """Retrieves and applies a named profile, updating the local UI state."""
        name = self.p_list.get()
        if name == "No Profiles Found": return
        
        res = self._api("POST", "/profiles/load", json={"name": name})
        if res and isinstance(res, dict):
            self._log(f"✅ Active Context: Profile '{name}' loaded.")
            self._cfg.update(res)
            # Synchronize UI entries with the new config values
            self.s_conc.delete(0, "end"); self.s_conc.insert(0, str(res.get("max_concurrent", 50)))
            self.s_tmo.delete(0, "end"); self.s_tmo.insert(0, str(res.get("timeout", 10)))
            self.s_dly.delete(0, "end"); self.s_dly.insert(0, str(res.get("rate_limit_delay", 0.1)))
            self.s_web.delete(0, "end"); self.s_web.insert(0, str(res.get("webhook", "")))
            self.s_tok.delete(0, "end"); self.s_tok.insert(0, str(res.get("claim_token", "")))
            self.s_ac.deselect()
            if res.get("auto_claim"): self.s_ac.select()
            if res.get("language"): self.s_lang.set(res["language"])
            self.save() # Commit changes to the engine immediately

    def get_current_cfg(self):
        """Harvests current UI values into a standardized configuration schema."""
        return {
            "username_length":  int(self._cfg.get("username_length", 4)),
            "max_concurrent":   int(self.s_conc.get() or 10),
            "timeout":          int(self.s_tmo.get() or 10),
            "rate_limit_delay": float(self.s_dly.get() or 0.1),
            "language":         self.s_lang.get(),
            "webhook":          self.s_web.get().strip() or None,
            "claim_token":      self.s_tok.get().strip() or "",
            "auto_claim":       bool(self.s_ac.get()),
            "notifications":    bool(self.s_notif.get()),
            "remove_proxies":   True,
            "health_check":     True,
        }

    def save(self):
        """Performs a master save: persists to disk and synchronizes the backend engine."""
        try:
            cfg = self.get_current_cfg()
            cfg["theme"] = self.s_theme.get()
        except ValueError as e:
            self._log(f"⚠️ Validation Error: {e}")
            return
        
        save_config(cfg) # Disk persistence
        self._cfg = cfg
        
        # Server Synchronization
        res = self._api("POST", "/config", json=cfg)
        self._log("✅ Session state synchronized." if res else "⚠️ Local save successful (Backend Offline).")
        return cfg
