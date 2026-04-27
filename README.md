# 🚀 CloudChecker Pro — High-Performance Discord Username Sniping Engine

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)
[![CustomTkinter](https://img.shields.io/badge/UI-CustomTkinter-orange.svg)](https://github.com/TomSchimansky/CustomTkinter)

**CloudChecker Pro** is an elite-grade desktop application designed for high-concurrency Discord username discovery and automated multi-account securing. Built with a decoupled architecture (Flask + CustomTkinter), it ensures 100% GUI responsiveness while maintaining extreme scanning throughput.

---

## ✨ Key Features

### 🎯 Elite Mode (Auto-Claimer)
- **Multi-Token Round-Robin**: Rotate through a fleet of Discord tokens to bypass rate limits and maximize sniping efficiency.
- **Sub-Second Precision**: Asynchronous checker logic ensures the millisecond a username becomes available, it is secured.
- **Webhook Integration**: Real-time notifications with rich Discord embeds for every successful hit.

### 🛡️ Professional Proxy Management
- **Fleet Resilience**: Advanced proxy rotation logic that prioritizes healthy nodes and manages "jailed" proxies automatically.
- **Live Telemetry**: Real-time monitoring of proxy latency, success rates, and health status.
- **Mass Import**: Simple copy-paste integration for large proxy lists (`host:port` or `auth@host:port`).

### 🚀 High-Fidelity UI/UX
- **Midnight Premium Theme**: A visually stunning, glassmorphism-inspired dark mode interface.
- **Live Dashboard**: Real-time KPI cards for Hits, Checked, and Remaining candidates.
- **Deduplicated Logger**: Clean, transparent activity feed that suppresses spam and highlights critical events.
- **Multi-Language Support**: Fully localized in English, Azerbaijani (Default), and Turkish.

---

## 🛠️ Technical Architecture

CloudChecker Pro utilizes a **Decoupled Service Pattern** to ensure stability:

- **Backend**: A localized Flask REST API managing the `AsyncChecker` engine, persistence layer, and proxy fleet.
- **Frontend**: A rigid CustomTkinter GUI that interacts with the backend via asynchronous signals.
- **Engine**: Pure `aiohttp` implementation for non-blocking network I/O.

```mermaid
graph LR
    A[GUI Client] <-->|Rest API| B[Flask Server]
    B <--> C[Async Discovery Engine]
    C --> D[Discord API]
    C --> E[Proxy Fleet]
    C --> F[Token Rotation]
```

---

## 📦 Installation

1. **Clone the Repository**
   ```bash
   git clone https://github.com/MuratMammadov/DiscordUsernameChecker.git
   cd DiscordUsernameChecker
   ```

2. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configuration**
   - Create a `.env` file in the root directory.
   - Add your [Discord Webhook URL](https://support.discord.com/hc/en-us/articles/228383668-Intro-to-Webhooks) for hit notifications.

4. **Launch**
   ```bash
   python main.py
   ```

---

## 📂 Project Structure

```text
├── src/
│   ├── checker/    # Discovery & Sniping Core
│   ├── server/     # Flask API Implementation
│   ├── gui/        # Theme, Panels, & Widgets
│   └── config.py   # Global Config Persistence
├── legacy/         # Archived monolithic scripts
├── data/           # Config & Persistent State
├── logs/           # Runtime diagnostic logs
└── main.py         # Primary Entry Point
```

---

## ⚖️ Disclaimer

This tool is for **educational and research purposes only**. Use of automated tools on Discord is subject to their Terms of Service. The developer is not responsible for any account terminations or misuse of this software.

---

<p align="center">
  Developed with ❤️ by <b>Murat Mammadov</b>
</p>
