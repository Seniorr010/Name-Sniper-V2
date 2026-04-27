"""
CloudChecker Pro — Proxy Management Panel
A sophisticated interface for managing the application's proxy fleet.
Supports mass-importing (host:port or user:pass@host:port) and provides 
real-time telemetry for proxy health, latency, and success/fail rates.
"""

import threading
import customtkinter as ctk
from src.gui.theme import theme, ACCENT, GREEN, RED_C, YELLOW
from src.gui.widgets.table import StyledTable
from src.gui.translate import tr


class ProxyPanel(ctk.CTkFrame):
    """
    Integrated Proxy Manager.
    Combines a raw text importer with a high-performance monitoring table.
    Includes an asynchronous testing engine to validate proxy health.
    """

    def __init__(self, master, api_call, log_msg, **kwargs):
        super().__init__(master, fg_color=theme.bg_dark, **kwargs)
        self._api = api_call
        self._log = log_msg
        
        # Configure responsive layout weights
        self.grid_columnconfigure((0, 1), weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        self._build()
        self.refresh_data()

    def _build(self):
        """Constructs the Proxy Panel UI components."""
        
        # ─── Panel Header & Global Controls ──────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", padx=30, pady=(24, 10))
        ctk.CTkLabel(hdr, text=tr.get("proxy_header"), font=("Segoe UI", 26, "bold"), text_color=theme.text_primary).pack(side="left")

        # Global 'Test All' trigger
        self.btn_test = ctk.CTkButton(
            hdr, text=f"⚡ {tr.get('proxy_btn_check')}", font=("Segoe UI", 12, "bold"),
            fg_color=ACCENT, text_color="#000", height=38, command=self.test_proxies
        )
        self.btn_test.pack(side="right")

        # Global 'Cleanup Dead' trigger
        self.btn_cleanup = ctk.CTkButton(
            hdr, text=f"🗑️ {tr.get('proxy_btn_cleanup')}", font=("Segoe UI", 12, "bold"),
            fg_color=RED_C, text_color="#fff", height=38, command=self.cleanup_dead
        )
        self.btn_cleanup.pack(side="right", padx=(0, 10))

        # Global 'Deduplicate' trigger
        self.btn_dedup = ctk.CTkButton(
            hdr, text=f"👯 {tr.get('proxy_btn_dedup')}", font=("Segoe UI", 12, "bold"),
            fg_color="#F39C12", text_color="#fff", height=38, command=self.deduplicate_proxies
        )
        self.btn_dedup.pack(side="right", padx=(0, 10))

        # ─── Left Pane: Mass Importer ───────────────────────────────────────
        import_f = ctk.CTkFrame(self, fg_color=theme.bg_card, corner_radius=12, border_width=1, border_color=theme.border)
        import_f.grid(row=1, column=0, sticky="nsew", padx=(20, 10), pady=(0, 20))
        import_f.grid_rowconfigure(1, weight=1)
        import_f.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(import_f, text=f"📥 {tr.get('proxy_btn_import')}", font=("Segoe UI", 12, "bold"), text_color=ACCENT).grid(row=0, column=0, sticky="w", padx=15, pady=12)
        
        # Raw text input for rapid copy-pasting of proxy lists
        self.raw_box = ctk.CTkTextbox(import_f, fg_color=theme.bg_input, font=("Consolas", 12), border_width=1, border_color=theme.border)
        self.raw_box.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 10))
        
        self.btn_save = ctk.CTkButton(
            import_f, text=tr.get("set_btn_save"), font=("Segoe UI", 11, "bold"),
            fg_color=theme.border, height=38, command=self.import_proxies
        )
        self.btn_save.grid(row=2, column=0, sticky="ew", padx=15, pady=(0, 15))

        # ─── Right Pane: Live Telemetry Table ─────────────────────────────
        table_f = ctk.CTkFrame(self, fg_color=theme.bg_card, corner_radius=12, border_width=1, border_color=theme.border)
        table_f.grid(row=1, column=1, sticky="nsew", padx=(10, 20), pady=(0, 20))
        table_f.grid_rowconfigure(1, weight=1)
        table_f.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(table_f, text=tr.get("proxy_status_header"), font=("Segoe UI", 12, "bold"), text_color=theme.text_primary).grid(row=0, column=0, sticky="w", padx=15, pady=12)

        # Performance table showing health, latency, and success ratios
        self.table = StyledTable(
            table_f, 
            columns=["ADDRESS", "STATUS", "LATENCY", "SUCCESS", "FAIL"],
            column_widths=[200, 100, 80, 80, 80]
        )
        self.table.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))

        # Register health-aware row tags
        self.table.tag_configure("active", foreground=GREEN)
        self.table.tag_configure("jailed", foreground=YELLOW)
        self.table.tag_configure("dead",   foreground=RED_C)

    def refresh_data(self):
        """
        Synchronizes the UI with the backend ProxyManager state.
        Fills the raw importer (on first load) and updates the status table.
        """
        res = self._api("GET", "/proxies/status")
        if not res: return
        
        # 1. Populate importer if it's currently empty
        if not self.raw_box.get("1.0", "end").strip():
            raw_list = res.get("raw", [])
            if raw_list:
                self.raw_box.insert("1.0", "\n".join(raw_list))

        # 2. Update the Monitoring Table
        proxies_raw = res.get("raw", [])
        stats = res.get("stats", {})
        
        self.table.clear()
        for p in proxies_raw:
            # Fallback for proxies not yet tested (pending status)
            s_data = stats.get(p, {"status": "pending", "latency": 0, "success": 0, "fail": 0})
            st = s_data["status"]
            ping = f"{int(s_data['latency']*1000)}ms" if s_data['latency'] > 0 else "-"
            
            self.table.insert(
                values=(p, st.upper(), ping, s_data["success"], s_data["fail"]), 
                tags=(st,)
            )

    def import_proxies(self):
        """Validates and pushes the local raw proxy list to the server implementation."""
        raw = self.raw_box.get("1.0", "end").strip().splitlines()
        proxies = [l.strip() for l in raw if l.strip()]
        
        res = self._api("POST", "/proxies/update", json={"proxies": proxies})
        if res:
            self._log(f"✅ Implementation synchronized: {len(proxies)} proxies imported.")
            self.refresh_data()
        else:
            self._log("⚠️ Synchronization Error: Could not update proxy list.")

    def test_proxies(self):
        """
        Initiates a comprehensive health check on all imported proxies.
        Runs in a background thread to prevent GUI lockup during network I/O.
        """
        self._log("🔄 Validating proxy fleet... this may take a moment.")
        self.btn_test.configure(state="disabled", text="⌛ TESTING...")
        
        def run_test():
            # Synchronous block relative to the thread, asynchronous to the UI
            res = self._api("POST", "/proxies/test")
            # Return resolution to the main thread for UI safe-updates
            self.after(0, lambda: self._on_test_done(res))
            
        threading.Thread(target=run_test, daemon=True).start()

    def _on_test_done(self, res):
        """Callback executed upon completion of the proxy testing cycle."""
        self.btn_test.configure(state="normal", text=f"⚡ {tr.get('proxy_btn_check')}")
        if res:
            self._log("✅ Fleet validation successful.")
            self.refresh_data()
        else:
            self._log("⚠️ Validation encountered errors.")

    def cleanup_dead(self):
        """Signals the server to purge all proxies currently flagged as non-operational."""
        self._log("🧹 Purging non-working proxies from the local database...")
        res = self._api("POST", "/proxies/cleanup")
        if res and res.get("ok"):
            count = res.get("removed_count", 0)
            self._log(f"✅ Successfully removed {count} dead proxs.")
            # Clear text box and refresh to reflect changes
            self.raw_box.delete("1.0", "end")
            self.refresh_data()
        else:
            err = res.get("error") if res else "Server unreachable"
            self._log(f"⚠️ Cleanup failed: {err}")

    def deduplicate_proxies(self):
        """Signals the server to remove identical proxy strings."""
        self._log("👯 Identifying and removing duplicate proxy configs...")
        res = self._api("POST", "/proxies/deduplicate")
        if res and res.get("ok"):
            count = res.get("removed_count", 0)
            self._log(f"✅ Successfully removed {count} duplicate proxs.")
            self.raw_box.delete("1.0", "end")
            self.refresh_data()
        else:
            err = res.get("error") if res else "Server unreachable"
            self._log(f"⚠️ Deduplication failed: {err}")

