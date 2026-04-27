"""
CloudChecker Pro — High-Performance Table Widget
A specialized CTK wrapper for ttk.Treeview that implements professional 
zebra-striping, numeric-aware sorting, and a bespoke dark theme.
"""

import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from src.gui.theme import theme, ACCENT


class StyledTable(ctk.CTkFrame):
    """
    A professional-grade Table widget that wraps ttk.Treeview.
    Integrated with CustomTkinter scrollbars and the application's design system.
    """

    def __init__(self, master, columns, column_widths=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Apply global ttk styles
        self._setup_style()

        self.columns = columns
        
        # ─── Core Treeview Initialization ─────────────────────────────────────
        self.tree = ttk.Treeview(
            self, 
            columns=columns, 
            show='headings', 
            style="Custom.Treeview",
            selectmode="browse"
        )
        
        # Column configuration & Sorting registration
        for i, col in enumerate(columns):
            self.tree.heading(
                col, 
                text=col.upper(), 
                command=lambda _col=col: self.sort_column(_col, False)
            )
            
            # Default to 100px if width not specified
            width = column_widths[i] if (column_widths and i < len(column_widths)) else 100
            self.tree.column(col, anchor="w", width=width, minwidth=50)

        self.tree.grid(row=0, column=0, sticky="nsew")

        # ─── Scrollbar Integration ───────────────────────────────────────────
        self.scrollbar = ctk.CTkScrollbar(self, orientation="vertical", command=self.tree.yview)
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=self.scrollbar.set)

        # Register Zebra-stripe tags for the alternating row look
        self.tree.tag_configure("even", background=theme.bg_input)
        self.tree.tag_configure("odd",  background=theme.bg_card)

    def _setup_style(self):
        """
        Configures the underlying TK 'clam' theme to align with CloudChecker's 
        premium dark aesthetics. Headings and rows are flattened to remove old 3D effects.
        """
        style = ttk.Style()
        
        # 'Clam' is used as it allows for the most consistent cross-platform customization
        if "clam" in style.theme_names():
            style.theme_use("clam")

        # Table Body Configuration
        style.configure("Custom.Treeview",
                        background=theme.bg_card,
                        foreground=theme.text_primary,
                        fieldbackground=theme.bg_card,
                        borderwidth=0,
                        font=("Segoe UI", 11),
                        rowheight=40)

        # Header Configuration — Modern Flat Design
        style.configure("Custom.Treeview.Heading",
                        background=theme.bg_sidebar,
                        foreground=theme.text_primary,
                        font=("Segoe UI", 10, "bold"),
                        borderwidth=1,
                        relief="flat")
        
        # Interactive Header Styles (Hover behavior)
        style.map("Custom.Treeview.Heading",
                  background=[('active', theme.hover)],
                  bordercolor=[('active', theme.border)])

        # Selection Highlight (Matches brand ACCENT)
        style.map("Custom.Treeview",
                  background=[('selected', ACCENT)],
                  foreground=[('selected', "#000000")])

    def sort_column(self, col, reverse):
        """
        Performs a stable sort on the treeview contents.
        Contains logic to detect and sort numeric data (latency, % etc) correctly.
        """
        l = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        
        # Robust numeric-aware sorting
        try:
            # Strips common suffixes (ms, %) to allow for float-based comparison
            l.sort(key=lambda t: float(t[0].replace("ms", "").replace("%", "").strip()), reverse=reverse)
        except ValueError:
            # Fallback to standard alphanumeric string sort
            l.sort(reverse=reverse)

        # Reorder items in the UI
        for index, (val, k) in enumerate(l):
            self.tree.move(k, "", index)

        # Toggle sort order for subsequent clicks
        self.tree.heading(col, command=lambda: self.sort_column(col, not reverse))
        
        # Re-apply alternating zebra tags to keep consistent row styling
        for i, item in enumerate(self.tree.get_children()):
            tags = list(self.tree.item(item, "tags"))
            for t in ["even", "odd"]: 
                if t in tags: tags.remove(t)
            tags.append("even" if i % 2 == 0 else "odd")
            self.tree.item(item, tags=tags)

    def insert(self, values, tags=()):
        """
        Inserts a new data row. 
        Calculates and applies the correct zebra tag automatically.
        """
        idx = len(self.tree.get_children())
        zebra = "even" if idx % 2 == 0 else "odd"
        combined_tags = list(tags) + [zebra]
        return self.tree.insert("", "end", values=values, tags=combined_tags)

    def clear(self):
        """Purges all items from the table."""
        for item in self.tree.get_children():
            self.tree.delete(item)

    def tag_configure(self, name, **kwargs):
        """Pass-through for configuring row-level tags (e.g. for highlighting hit rows)."""
        self.tree.tag_configure(name, **kwargs)
