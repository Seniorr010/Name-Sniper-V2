import asyncio
import itertools
import threading
import time
import random
from datetime import datetime, timedelta
import os
from pathlib import Path

import flet as ft
import aiohttp

# Import backend engine and config from the existing project structure
from src.checker.engine import AsyncChecker
from src.checker.combos import load_or_generate
from src.config import (
    load_config, save_config, get_project_root, get_names_path, 
    get_hits_path, get_webhook_url, list_profiles, load_profile, save_profile,
    get_api_key
)
from src.logger import log

# Theme colors from desktop app
ACCENT = "#00d4ff"
GREEN = "#22c55e"
RED = "#ef4444"
YELLOW = "#facc15"
BG_DARK = "#0b0b0f"
BG_CARD = "#13131a"
BG_SIDEBAR = "#0f0f16"

class CloudCheckerMobile:
    def __init__(self, page: ft.Page):
        self.page = page
        self.page.title = "CloudChecker Pro Mobile"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.bgcolor = BG_DARK
        self.page.padding = 0
        self.page.window_width = 400
        self.page.window_height = 800
        
        # State Management
        self.engine = None
        self.is_running = False
        self._cfg = load_config()
        self.start_ts = 0
        
        # Dashboard Data
        self.stats = {
            "works": 0, "taken": 0, "rps": 0, "done": 0, "total": 0, "elapsed": 0, "eta": "--:--:--"
        }
        self.history = [] # For the live feed
        self.hits = []    # Shared hits list
        
        self.build_ui()
        
    def build_ui(self):
        # ─── Navigation ──────────────────────────────────────────────────────
        self.tabs = ft.Tabs(
            selected_index=0,
            animation_duration=300,
            tabs=[
                ft.Tab(text="Dashboard", icon=ft.icons.DASHBOARD),
                ft.Tab(text="Wordlist", icon=ft.icons.LIST),
                ft.Tab(text="Proxies", icon=ft.icons.SECURITY),
                ft.Tab(text="Settings", icon=ft.icons.SETTINGS),
            ],
            expand=1,
            on_change=self.tab_changed
        )
        
        # ─── Dashboard Tab ───────────────────────────────────────────────────
        self.stat_cards = ft.Row([
            self.create_stat_card("Available", "0", GREEN),
            self.create_stat_card("Taken", "0", RED),
        ], spacing=10)
        
        self.stat_cards_2 = ft.Row([
            self.create_stat_card("RPS", "0", ft.colors.WHITE),
            self.create_stat_card("Time", "0s", ft.colors.WHITE),
        ], spacing=10)

        self.pbar = ft.ProgressBar(value=0, color=ACCENT, bgcolor="#1e1e2e", height=12, border_radius=6)
        self.prog_label = ft.Text("0 / 0 (0%)", size=13, color=ft.colors.GREY_400)
        self.eta_label = ft.Text("ETA: --:--:--", size=13, color=ft.colors.GREY_400)
        
        self.btn_start = ft.Container(
            content=ft.Row([ft.Icon(ft.icons.PLAY_ARROW), ft.Text("START SCAN", weight="bold")], alignment="center"),
            bgcolor=ACCENT, border_radius=12, padding=15, on_click=self.start_scan_clicked, animate=ft.animation.Animation(300, "easeOut")
        )
        self.btn_stop = ft.Container(
            content=ft.Row([ft.Icon(ft.icons.STOP), ft.Text("STOP", weight="bold")], alignment="center"),
            bgcolor=RED, border_radius=12, padding=15, on_click=self.stop_scan_clicked, disabled=True, opacity=0.5
        )

        self.history_list = ft.ListView(expand=True, spacing=5, padding=10)
        
        self.dashboard_tab = ft.Column([
            ft.Container(height=10),
            ft.Container(content=self.stat_cards, padding=ft.padding.symmetric(horizontal=15)),
            ft.Container(content=self.stat_cards_2, padding=ft.padding.symmetric(horizontal=15)),
            ft.Container(
                content=ft.Column([
                    ft.Row([ft.Text("Progress", weight="bold"), self.prog_label], alignment="spaceBetween"),
                    self.pbar,
                    ft.Row([self.eta_label, ft.Text("Proxies: Live", size=11)], alignment="spaceBetween"),
                ], spacing=10),
                padding=20, bgcolor=BG_CARD, border_radius=15, margin=ft.margin.symmetric(horizontal=15)
            ),
            ft.Container(content=ft.Row([self.btn_start, self.btn_stop], spacing=10), padding=15),
            ft.Container(content=ft.Text("Live Feed", size=16, weight="bold"), padding=ft.padding.only(left=20, top=10)),
            ft.Container(content=self.history_list, expand=True, padding=ft.padding.symmetric(horizontal=10))
        ], expand=True, scroll=ft.ScrollMode.HIDDEN)

        # ─── Wordlist Tab ───────────────────────────────────────────────────
        self.wordlist_view = ft.ListView(expand=True, spacing=1)
        self.wordlist_tab = ft.Column([
            ft.Container(content=ft.Text("Current Wordlist Status", size=16, weight="bold"), padding=20),
            ft.Container(content=self.wordlist_view, expand=True)
        ])

        # ─── Settings Tab ────────────────────────────────────────────────────
        self.settings_tab = ft.Column([
            ft.Container(content=ft.Text("Application Settings", size=18, weight="bold"), padding=20),
            ft.Container(
                content=ft.Column([
                    self.create_setting_field("Threads", str(self._cfg["threads"]), "threads"),
                    self.create_setting_field("Timeout", str(self._cfg["timeout"]), "timeout"),
                    self.create_setting_field("Username Length", str(self._cfg["username_length"]), "username_length"),
                ], spacing=15),
                padding=20
            ),
            ft.Container(
                content=ft.ElevatedButton("SAVE CONFIG", bgcolor=ACCENT, color=BG_DARK, on_click=self.save_cfg_clicked),
                padding=20, alignment=ft.alignment.center
            )
        ], scroll=ft.ScrollMode.AUTO)

        self.content_container = ft.Container(content=self.dashboard_tab, expand=True)
        
        self.page.add(
            ft.Container(
                content=ft.Row([
                    ft.Text("⚡ CloudPro", size=22, weight="bold", color=ACCENT),
                    ft.IconButton(ft.icons.NOTIFICATIONS, icon_color=ft.colors.GREY_500)
                ], alignment="spaceBetween"),
                padding=ft.padding.only(left=20, right=10, top=15, bottom=10)
            ),
            self.tabs,
            self.content_container
        )

    def create_stat_card(self, label, value, color):
        return ft.Container(
            content=ft.Column([
                ft.Text(label, size=11, color=ft.colors.GREY_500, font_family="JetBrains Mono"),
                ft.Text(value, size=22, weight="bold", color=color, font_family="JetBrains Mono")
            ], alignment="center", spacing=2),
            bgcolor=BG_CARD, padding=12, border_radius=12, expand=True, border=ft.border.all(1, "#1e1e2e")
        )

    def create_setting_field(self, label, value, key):
        return ft.Column([
            ft.Text(label, size=13, color=ft.colors.GREY_400),
            ft.TextField(value=value, bgcolor=BG_DARK, border_color="#303040", border_radius=10, dense=True, on_change=lambda e: self.update_temp_cfg(key, e.data))
        ], spacing=5)

    def update_temp_cfg(self, key, val):
        try:
            if val.isdigit(): self._cfg[key] = int(val)
            else: self._cfg[key] = val
        except: pass

    def save_cfg_clicked(self, e):
        save_config(self._cfg)
        self.page.snack_bar = ft.SnackBar(ft.Text("Configuration Saved ✅"))
        self.page.snack_bar.open = True
        self.page.update()

    def tab_changed(self, e):
        idx = self.tabs.selected_index
        if idx == 0: self.content_container.content = self.dashboard_tab
        elif idx == 1: self.content_container.content = self.wordlist_tab
        elif idx == 3: self.content_container.content = self.settings_tab
        self.page.update()

    async def start_scan_clicked(self, e):
        if self.is_running: return
        self.is_running = True
        self.btn_start.disabled = True
        self.btn_start.opacity = 0.5
        self.btn_stop.disabled = False
        self.btn_stop.opacity = 1
        self.page.update()
        
        # Start Engine
        asyncio.create_task(self.run_engine_task())
        asyncio.create_task(self.poll_ui_task())

    async def stop_scan_clicked(self, e):
        if self.engine:
            self.engine.stop_event.set()
        self.is_running = False
        self.btn_start.disabled = False
        self.btn_start.opacity = 1
        self.btn_stop.disabled = True
        self.btn_stop.opacity = 0.5
        self.page.update()

    async def run_engine_task(self):
        try:
            self.start_ts = time.time()
            self.stats = {k: 0 for k in self.stats}
            self.stats["eta"] = "--:--:--"
            
            # Load wordlist
            names_path = get_names_path()
            combos = load_or_generate(names_path, self._cfg["username_length"], cfg=self._cfg)
            self.stats["total"] = len(combos)
            
            # Load proxies
            proxies_path = get_project_root() / "data" / "proxies.txt"
            proxies = [l.strip() for l in proxies_path.read_text(encoding="utf-8").splitlines() if l.strip()] if proxies_path.exists() else []

            self.engine = AsyncChecker(
                proxies=proxies,
                max_concurrent=self._cfg.get("max_concurrent", 50),
                timeout=self._cfg.get("timeout", 10),
                webhook_url=get_webhook_url()
            )
            
            asyncio.create_task(self.engine.rps_loop())
            
            queue = asyncio.PriorityQueue()
            for c in combos: await queue.put((10, random.random(), c))
            
            async with aiohttp.ClientSession() as session:
                workers = [asyncio.create_task(self.worker_loop(session, queue)) for _ in range(self._cfg["threads"])]
                await queue.join()
                for w in workers: w.cancel()
                
            self.is_running = False
        except Exception as ex:
            log.error(f"Mobile Engine Error: {ex}")
            self.is_running = False

    async def worker_loop(self, session, queue):
        while self.is_running and not self.engine.stop_event.is_set():
            prio, _, name = await queue.get()
            try:
                hit, _ = await self.engine.check_one(session, name, None)
                if hit is None: # Retry logic
                    await queue.put((5, random.random(), name))
                    continue
                
                self.stats["done"] += 1
                if hit: self.stats["works"] += 1
                else: self.stats["taken"] += 1
                
            finally:
                queue.task_done()

    async def poll_ui_task(self):
        while self.is_running:
            if not self.engine:
                await asyncio.sleep(0.5)
                continue
            
            # Update Statistics
            self.stat_cards.controls[0].content.controls[1].value = str(self.engine.works)
            self.stat_cards.controls[1].content.controls[1].value = str(self.engine.taken)
            self.stat_cards_2.controls[0].content.controls[1].value = str(self.engine.rps)
            
            elapsed = int(time.time() - self.start_ts)
            self.stat_cards_2.controls[1].content.controls[1].value = f"{elapsed}s"
            
            pct = self.stats["done"] / self.stats["total"] if self.stats["total"] > 0 else 0
            self.pbar.value = pct
            self.prog_label.value = f"{self.stats['done']:,} / {self.stats['total']:,} ({pct*100:.1f}%)"
            
            # ETA calculation
            if self.engine.rps > 0:
                rem = (self.stats["total"] - self.stats["done"]) / self.engine.rps
                self.eta_label.value = f"ETA: {str(timedelta(seconds=int(rem)))}"
            
            # Live Feed Sync (Last 15 items)
            if self.engine.history:
                self.history_list.controls.clear()
                for item in list(self.engine.history)[:15]:
                    color = GREEN if item["status"] == "Available" else (RED if item["status"] == "Taken" else YELLOW)
                    self.history_list.controls.append(
                        ft.Container(
                            content=ft.Row([
                                ft.Column([
                                    ft.Text(f"@{item['user']}", size=14, weight="bold"),
                                    ft.Text(item["proxy"], size=10, color=ft.colors.GREY_500),
                                ], spacing=2),
                                ft.Text(item["status"], color=color, weight="bold", size=12)
                            ], alignment="spaceBetween"),
                            padding=12, bgcolor="#161620", border_radius=10, border=ft.border.all(1, "#1e1e2e")
                        )
                    )

            self.page.update()
            await asyncio.sleep(1)

def main(page: ft.Page):
    CloudCheckerMobile(page)

if __name__ == "__main__":
    ft.app(target=main)
