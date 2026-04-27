"""
CloudChecker Pro — Token Management Panel
Facilitates multi-account Auto-Claiming by managing a fleet of Discord tokens.
Integrates with the AsyncChecker engine to provide round-robin 
username securing capabilities across multiple identity providers.
"""

import customtkinter as ctk
from src.gui.theme import theme, ACCENT, GREEN
from src.gui.widgets.table import StyledTable
from src.gui.translate import tr


class TokensPanel(ctk.CTkFrame):
    """
    Integrated Token Manager.
    Allows for bulk importing of Discord account tokens and provides 
    a masked status view to ensure security while monitoring 'Elite' mode health.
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
        """Constructs the Token Panel UI components."""
        
        # ─── Page Header ─────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", padx=30, pady=(24, 10))
        ctk.CTkLabel(hdr, text=tr.get("tok_header"), font=("Segoe UI", 26, "bold"), text_color=theme.text_primary).pack(side="left")

        # ─── Left Pane: Token Importer ──────────────────────────────────────
        import_f = ctk.CTkFrame(self, fg_color=theme.bg_card, corner_radius=12, border_width=1, border_color=theme.border)
        import_f.grid(row=1, column=0, sticky="nsew", padx=(20, 10), pady=(0, 20))
        import_f.grid_rowconfigure(1, weight=1)
        import_f.grid_columnconfigure(0, weight=1)

        # Instruction label with raw-string safety for localization keys
        ctk.CTkLabel(import_f, text=rf"📥 {tr.get('tok_import_desc')}", font=("Segoe UI", 12, "bold"), text_color=ACCENT).grid(row=0, column=0, sticky="w", padx=15, pady=12)
        
        # Large textbox for rapid multi-token pasting
        self.raw_box = ctk.CTkTextbox(import_f, fg_color=theme.bg_input, font=("Consolas", 12), border_width=1, border_color=theme.border)
        self.raw_box.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 10))
        
        self.btn_save = ctk.CTkButton(
            import_f, text=tr.get("tok_btn_import"), font=("Segoe UI", 11, "bold"),
            fg_color=theme.border, height=38, command=self.import_tokens
        )
        self.btn_save.grid(row=2, column=0, sticky="ew", padx=15, pady=(0, 15))

        # ─── Right Pane: Active Fleet Status ────────────────────────────────
        table_f = ctk.CTkFrame(self, fg_color=theme.bg_card, corner_radius=12, border_width=1, border_color=theme.border)
        table_f.grid(row=1, column=1, sticky="nsew", padx=(10, 20), pady=(0, 20))
        table_f.grid_rowconfigure(1, weight=1)
        table_f.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(table_f, text=tr.get("tok_status_header"), font=("Segoe UI", 12, "bold"), text_color=theme.text_primary).grid(row=0, column=0, sticky="w", padx=15, pady=12)

        # UI Table for monitoring active token rotations
        self.table = StyledTable(
            table_f, 
            columns=["TOKEN", "STATUS"],
            column_widths=[300, 100]
        )
        self.table.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        self.table.tag_configure("active", foreground=GREEN)

    def refresh_data(self):
        """
        Synchronizes the UI with the backend Token list.
        Performs security masking to prevent full token exposure in the dashboard view.
        """
        res = self._api("GET", "/tokens/status")
        if not res: return
        
        # Populate raw box if empty
        if not self.raw_box.get("1.0", "end").strip():
            raw_list = res.get("raw", [])
            if raw_list:
                self.raw_box.insert("1.0", "\n".join(raw_list))

        # Populate Status Table with masked identifiers
        tokens_raw = res.get("raw", [])
        self.table.clear()
        for t in tokens_raw:
            # Masking Logic: Displays only the start and end of the token string
            masked = f"{t[:10]}...{t[-5:]}" if len(t) > 20 else t
            self.table.insert(values=(masked, "ACTIVE"), tags=("active",))

    def import_tokens(self):
        """Passes the raw token set to the server for live engine rotation integration."""
        raw = self.raw_box.get("1.0", "end").strip().splitlines()
        tokens = [l.strip() for l in raw if l.strip()]
        
        res = self._api("POST", "/tokens/update", json={"tokens": tokens})
        if res:
            self._log(f"✅ Token fleet synchronized: {len(tokens)} accounts active.")
            self.refresh_data()
        else:
            self._log("⚠️ Synchronization Error: Token update failed.")
