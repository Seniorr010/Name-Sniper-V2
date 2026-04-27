"""
CloudChecker Pro — Reusable GUI Component Library
A collection of high-performance, themed widgets designed for real-time monitoring 
and data visualization within the CustomTkinter ecosystem.
"""

import customtkinter as ctk
from src.gui.theme import theme, ACCENT
from .table import StyledTable


def make_card(parent, title: str, value: str = "0", accent: str = ACCENT) -> tuple:
    """
    Stat Card Factory.
    Produces a rigid, themed container for visualizing Key Performance Indicators (KPIs).
    Uses non-propagating grid/pack constraints to prevent UI 'jumping' during value updates.
    
    Returns:
        tuple: (ctk.CTkFrame container, ctk.CTkLabel value_label)
    """
    frame = ctk.CTkFrame(
        parent,
        fg_color=theme.bg_card,
        corner_radius=14,
        border_width=1,
        border_color=theme.border,
        width=160,
        height=90
    )
    # Lock dimensions to ensure layout stability in dynamic grids
    frame.grid_propagate(False) 
    frame.pack_propagate(False) 
    
    ctk.CTkLabel(frame, text=title, font=("Segoe UI", 11), text_color=theme.text_dim).pack(pady=(14, 0))
    lbl = ctk.CTkLabel(frame, text=value, font=("Segoe UI", 25, "bold"), text_color=accent)
    lbl.pack(pady=(0, 10))
    
    return frame, lbl


class LiveFeed(ctk.CTkTextbox):
    """
    High-Performance Live Telemetry Feed.
    A memory-safe scrolling text buffer designed for high-frequency event logging.
    Automatically caps the internal line count to prevent GUI degradation over long sessions.
    """

    def __init__(self, master, maxlines: int = 200, **kwargs):
        """
        Initializes the feed with a fixed-size buffer.
        
        Args:
            maxlines (int): Maximum number of lines to retain in memory. Defaults to 200.
        """
        kwargs.setdefault("fg_color", theme.bg_card)
        kwargs.setdefault("font", ("Consolas", 11))
        kwargs.setdefault("state", "disabled")
        kwargs.setdefault("wrap", "none")
        super().__init__(master, **kwargs)
        self._maxlines = maxlines

    def append_line(self, text: str):
        """
        Thread-safe (UI-safe) method to append a new event to the feed.
        Enforces the 'maxlines' constraint by purging the oldest entries.
        """
        self.configure(state="normal")
        self.insert("end", text + "\n")
        
        # Performance Guard: Truncate older data once threshold is reached
        line_count = int(self.index("end-1c").split(".")[0])
        if line_count > self._maxlines:
            self.delete("1.0", f"{line_count - self._maxlines + 1}.0")
            
        self.see("end") # Follow the latest stream
        self.configure(state="disabled")

    def clear(self):
        """Purges the current telemetry buffer."""
        self.configure(state="normal")
        self.delete("1.0", "end")
        self.configure(state="disabled")
