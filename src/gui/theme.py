"""
CloudChecker Pro — Unified Design System
Defines the color tokens and theme logic used across all GUI components.
Implements a 'Style Token' pattern to ensure visual consistency between Dark and Light modes.
"""

# ─── Brand Color Palette ──────────────────────────────────────────────────
# These colors represent the 'Pro' identity of the application.
ACCENT       = "#00d4ff"  # Electric Cyan — Primary action color
GREEN        = "#22c55e"  # Emerald Green — Success and 'Available' status
RED_C        = "#ef4444"  # Crimson Red  — Error and 'Taken' status
YELLOW       = "#facc15"  # Amber Yellow  — Warning and 'Proxy Test' status


class Theme:
    """
    Manages the application's visual state.
    Provides semantic color tokens (bg_dark, text_primary, etc.) that adapt 
    dynamically based on the active appearance mode.
    """

    def __init__(self, mode: str = "dark"):
        self.set_mode(mode)

    def set_mode(self, mode: str):
        """
        Updates all internal tokens.
        'Dark' mode uses a deep 'Midnight' palette (#0B0B0F) for maximum contrast 
        and eye-comfort during long scanning sessions.
        """
        self.mode = mode.lower()
        if self.mode == "dark":
            self.bg_dark    = "#0b0b0f"  # Deep midnight background
            self.bg_card    = "#13131a"  # Elevated dashboard cards
            self.bg_sidebar = "#0f0f16"  # Sidebar contrast
            self.bg_input   = "#1a1a24"  # Input field background
            self.text_primary = "#f0f0f0" # High-contrast reading text
            self.text_dim   = "#6b6b80"  # Tertiary/Metadata text
            self.border     = "#1e1e2e"  # Subtle separators
            self.hover      = "#1e1e2e"  # Button hover state
            self.hit_bg     = "#064e3b"  # Success row highlight (Dense Green)
            self.row_bg     = "#1e1e2e"  # Standard list row background
        else:
            # Traditional Light Mode palette for accessibility fallback
            self.bg_dark    = "#f5f5f7"
            self.bg_card    = "#ffffff"
            self.bg_sidebar = "#eaeaef"
            self.bg_input   = "#e8e8ed"
            self.text_primary = "#1a1a2e"
            self.text_dim   = "#6b6b80"
            self.border     = "#d0d0d8"
            self.hover      = "#d8d8e0"
            self.hit_bg     = "#d1fae5"
            self.row_bg     = "#e8e8ed"

    # Convenience aliases for global brand colors
    accent  = ACCENT
    green   = GREEN
    red     = RED_C
    yellow  = YELLOW


# ─── Global Theme Instance ───────────────────────────────────────────────
# Components should import this instance to stay synchronized.
theme = Theme("dark")
