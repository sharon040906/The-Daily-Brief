"""Start the gateway and the dashboard together:  python start.py"""
import socket
import subprocess
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent


def port_busy(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def setup_gnews_key():
    env = HERE / ".env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    if "GNEWS_API_KEY=" in text and "replace_with" not in text:
        return
    key = input("Paste your GNews API key (or press Enter for sample news): ").strip()
    if key:
        kept = [l for l in text.splitlines() if not l.startswith("GNEWS_API_KEY=")]
        env.write_text("\n".join(kept + [f"GNEWS_API_KEY={key}"]) + "\n", encoding="utf-8")


def main():
    setup_gnews_key()
    if port_busy(8001):
        sys.exit("Port 8001 is already in use. Close the old uvicorn terminal/server, then run this again.")

    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", "8001"], cwd=HERE)
    try:
        for _ in range(60):
            if api.poll() is not None:
                sys.exit("The API crashed on startup. Read the error printed above.")
            try:
                if requests.get("http://127.0.0.1:8001/health", timeout=1).ok:
                    break
            except requests.RequestException:
                time.sleep(0.5)
        else:
            sys.exit("The API did not start in 30 seconds.")

        print("API is running. Starting the dashboard...")
        subprocess.run([sys.executable, "-m", "streamlit", "run", "dashboard.py"], cwd=HERE)
    except KeyboardInterrupt:
        pass
    finally:
        api.terminate()


if __name__ == "__main__":
    main()
