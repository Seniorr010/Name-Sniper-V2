"""
CloudChecker Pro — Primary Launcher
Orchestrates the lifecycle of the application by bootsrapping the 
backend API server as a managed subprocess and launching the GUI.
Handles graceful shutdown and resource cleanup across both layers.
"""

import subprocess
import sys
import time
import os
from pathlib import Path

# Resolve the absolute root for relative resource paths
is_frozen_root = getattr(sys, 'frozen', False)
if is_frozen_root:
    PROJECT_ROOT = Path(sys.executable).parent
else:
    PROJECT_ROOT = Path(__file__).resolve().parent


def main():
    """
    Main Entry Point.
    Initializes the execution environment, starts the server-side logic, 
    and hands over control to the GUI main-loop.
    """
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--server":
        from src.server.app import run_server
        run_server()
        sys.exit(0)
    # ─── Environment Integrity ───────────────────────────────────────────
    # Ensure standard runtime directories exist before execution
    for d in ("data", "logs", "results"):
        (PROJECT_ROOT / d).mkdir(exist_ok=True)

    # ─── Backend Service Orchestration ────────────────────────────────────
    print("[CloudChecker Pro] Initializing backend service...")
    
    # Start the Flask API server as a detached subprocess
    # We use CREATE_NO_WINDOW on Windows to keep the background service silent
    is_frozen = getattr(sys, 'frozen', False)
    cmd = [sys.executable, "--server"] if is_frozen else [sys.executable, "-m", "src.server.app"]

    server_proc = subprocess.Popen(
        cmd,
        cwd=str(PROJECT_ROOT),
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )

    # Allow the server to bind to the local port and initialize the engine
    time.sleep(1.5)

    # Startup validation
    if server_proc.poll() is not None:
        print("[CloudChecker Pro] FATAL: Backend service failed to initialize.")
        sys.exit(1)

    # ─── Frontend Entry ──────────────────────────────────────────────────
    print("[CloudChecker Pro] Launching GUI interface...")
    try:
        from src.gui.app import run_gui
        run_gui()
    finally:
        # ─── Graceful Shutdown Sequence ──────────────────────────────────────
        # Ensures the backend process is terminated when the GUI window is closed
        print("[CloudChecker Pro] Terminating backend resources...")
        server_proc.terminate()
        try:
            # Wait for clean exit, force kill if server hangs
            server_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server_proc.kill()
        print("[CloudChecker Pro] Shutdown complete.")


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
