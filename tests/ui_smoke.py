"""Optional real-browser CSV workflow check. Run with a Playwright-enabled venv.

Uses dedicated local ports, a temporary database and the installed Edge/Chrome.
No customer data, workspace database or persistent browser profile is used.
"""
import csv
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from urllib.request import urlopen

from cryptography.fernet import Fernet
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def wait_for(url, process):
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError(f"Server exited with {process.returncode}")
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError(f"Server did not start: {url}")


def main():
    processes = []
    with tempfile.TemporaryDirectory(prefix="churn-browser-") as temporary:
        directory = Path(temporary)
        env = dict(os.environ, DATABASE_URL=f"sqlite:///{(directory / 'browser.db').as_posix()}",
                   REDIS_URL="memory://", TASK_ALWAYS_EAGER="true", APP_ENV="development",
                   MODEL_ARTIFACT_DIR=str(directory / 'models'),
                   JWT_SECRET_KEY=secrets.token_urlsafe(48),
                   CREDENTIALS_ENCRYPTION_KEY=Fernet.generate_key().decode(),
                   CHURN_API_TARGET="http://127.0.0.1:8011")
        history = directory / "history.csv"
        with history.open("w", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(["order_id", "customer_id", "order_date", "order_value"])
            for cid in range(80):
                for day in range(cid % 5, 721 if cid < 40 else 201, 20):
                    writer.writerow([f"{cid}-{day}", str(cid), (datetime(2022, 1, 1) + timedelta(days=day)).isoformat(), 20 + cid])
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        with (directory / "servers.log").open("w+") as log:
            try:
                api = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8011"], cwd=ROOT, env=env, stdout=log, stderr=log, creationflags=flags)
                processes.append(api)
                frontend = subprocess.Popen([shutil.which("node"), str(ROOT / "frontend/node_modules/vite/bin/vite.js"), "--host", "127.0.0.1", "--port", "3001", "--strictPort"], cwd=ROOT / "frontend", env=env, stdout=log, stderr=log, creationflags=flags)
                processes.append(frontend)
                wait_for("http://127.0.0.1:8011/health", api)
                wait_for("http://127.0.0.1:3001", frontend)
                print("Temporary API and frontend ready", flush=True)
                executable = next((path for path in [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe"] if Path(path).exists()), None)
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=executable, headless=True)
                    try:
                        page = browser.new_page(viewport={"width": 1440, "height": 1000})
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.goto("http://127.0.0.1:3001")
                        page.get_by_role("button", name="Create an account", exact=True).click()
                        page.get_by_label("Email", exact=True).fill(f"smoke-{secrets.token_hex(5)}@browser-test.com")
                        page.get_by_label("Password", exact=True).fill("browser-test-password-123")
                        page.get_by_label("Workspace name").fill("Browser smoke workspace")
                        page.get_by_role("button", name="Create account", exact=True).click()
                        expect(page.get_by_role("heading", name="Welcome to Churn Copilot")).to_be_visible()
                        page.get_by_role("link", name="Ingest", exact=True).click()
                        page.get_by_label("Transaction CSV", exact=True).set_input_files(history)
                        expect(page.get_by_role("button", name="Import and train")).to_be_enabled()
                        page.get_by_role("button", name="Import and train").click()
                        expect(page.get_by_text("Scored customers", exact=True)).to_be_visible(timeout=120000)
                        expect(page.get_by_text("Model evaluation · Logistic regression", exact=True)).to_be_visible()
                        page.get_by_role("link", name="Customers", exact=True).click()
                        expect(page.locator("tbody a").first).to_be_visible()
                        page.locator("tbody a").first.click()
                        expect(page.get_by_role("heading", name="Order history", exact=True)).to_be_visible()
                        page.get_by_role("link", name="Playbooks", exact=True).click()
                        expect(page.locator("details")).to_have_count(6)
                        page.get_by_role("button", name="Sign out", exact=True).click()
                        expect(page.get_by_role("button", name="Sign in", exact=True)).to_be_visible()
                        assert not errors, errors
                        print("PASS: account creation, CSV import, actual training, dashboard, logistic regression evaluation, customers, order history, playbooks, and sign out", flush=True)
                    finally:
                        browser.close()
            except Exception:
                log.flush(); log.seek(0)
                print(log.read()[-8000:], file=sys.stderr)
                raise
            finally:
                for process in reversed(processes):
                    if os.name == "nt":
                        # The Windows virtualenv launcher can spawn a child interpreter.
                        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                    else:
                        process.terminate()
                    process.wait(timeout=20)


if __name__ == "__main__":
    main()
