import os
import subprocess
from pathlib import Path

def main():
    print("Starting build process for CloudChecker Pro...")
    
    # We must explicitly add the CustomTkinter asset modules directly into the PyInstaller bundle.
    import customtkinter
    ctk_path = Path(customtkinter.__file__).parent
    
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--onedir",       # Using a directory instead of a single executable file for better raw performance (no temporal unzip time)
        "--windowed",     # Remove the backend CMD console wrapper
        "--name", "CloudChecker Pro",
        "--add-data", f"{ctk_path}{os.pathsep}customtkinter/",
        "main.py"
    ]
    
    print("Executing PyInstaller compiler...")
    print(f"Command: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)
    print("\n-------------------------------------------")
    print("Build complete! Your executable is located at:")
    print("dist/CloudChecker Pro/CloudChecker Pro.exe")
    print("-------------------------------------------")

if __name__ == "__main__":
    main()
