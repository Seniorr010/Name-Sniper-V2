"""
CloudChecker Pro — System Logs Panel
Provides a tail-view of the application's persistent log file.
Facilitates real-time debugging and event auditing through a managed UI buffer.
"""

import customtkinter as ctk
from src.gui.theme import theme, RED_C
from src.config import get_log_path


class LogsPanel(ctk.CTkFrame):
    """
    System Log Viewer.
    Reads directly from the internal log file to provide an 
    unfiltered view of engine events and API interactions.
    """

    def __init__(self, master, log_msg, **kwargs):
        super().__init__(master, fg_color=theme.bg_dark, **kwargs)
        self._log = log_msg
        
        # Configure layout to allow the log box to expand
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        self._build()

    def _build(self):
        """Constructs the log visualization layout."""
        
        # ─── Panel Header & File Actions ─────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", padx=30, pady=24)
        
        ctk.CTkLabel(hdr, text="System Logs", font=("Segoe UI", 26, "bold"), text_color=theme.text_primary).pack(side="left")
        
        # Destructive Action: Purge log file from disk
        ctk.CTkButton(hdr, text="Clear File", fg_color=theme.border, text_color=RED_C, command=self._clear_logs).pack(side="right")
        
        # Refresh Signal
        ctk.CTkButton(hdr, text="Refresh", fg_color=theme.border, command=self.refresh).pack(side="right", padx=10)

        # ─── Main Log Output ───────────────────────────────────────────────
        # Uses a non-editable CTK Textbox as the primary viewing area
        self.log_box = ctk.CTkTextbox(self, fg_color=theme.bg_card, font=("Consolas", 11), state="disabled", border_width=1, border_color=theme.border)
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=30, pady=(0, 30))
        
        self.refresh()

    def refresh(self):
        """
        Synchronizes the UI buffer with the log file on disk.
        To maintain performance, only the last 200 lines are loaded into the UI.
        """
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        
        log_path = get_log_path()
        try:
            if log_path.exists():
                with open(log_path, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                # Tail-load the log to prevent UI saturation with large files
                self.log_box.insert("1.0", "".join(lines[-200:]))
        except OSError:
            self.log_box.insert("1.0", "(CRITICAL: Unable to access log file)")
            
        self.log_box.see("end") # Auto-scroll to the latest event
        self.log_box.configure(state="disabled")

    def _clear_logs(self):
        """Truncates the log file on disk and refreshes the viewing area."""
        log_path = get_log_path()
        try:
            log_path.write_text("", encoding="utf-8")
            self._log("🗑️ Local log file purged.")
            self.refresh()
        except OSError as e:
            self._log(f"⚠️ Disk Error: Could not clear logs: {e}")
