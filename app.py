import json
import os
import random
import sys
import time
from datetime import datetime
from urllib.parse import urlsplit

import requests
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

load_dotenv()

EMAIL = os.getenv("NAUKRI_EMAIL")
PASSWORD = os.getenv("NAUKRI_PASSWORD")
RESUME_URL = os.getenv("RESUME_URL")
REFRESH_INTERVAL_HOURS = float(os.getenv("REFRESH_INTERVAL_HOURS", "10"))
JITTER_FRACTION = float(os.getenv("JITTER_FRACTION", "0.25"))
CHROME_BIN = os.getenv("CHROME_BIN", "/usr/bin/chromium")
CHROMEDRIVER_PATH = os.getenv("CHROMEDRIVER_PATH", "/usr/bin/chromedriver")
CONFIG_PATH = os.getenv("CONFIG_PATH", "config.json")

DEFAULT_SELECTORS = {
    # These are best-guess XPaths for Naukri's "Resume headline" edit widget.
    # Verify/adjust them against the real page while testing locally —
    # Naukri's DOM changes over time and differs by account type.
    "headline_edit_button": "//div[contains(@class,'resumeHeadline')]//span[contains(@class,'edit')]",
    "headline_textarea": "//textarea[contains(@id,'resumeHeadline') or contains(@class,'resumeHeadline')]",
    "headline_save_button": "//button[contains(text(),'Save')]",
}


def load_config() -> dict:
    if not os.path.exists(CONFIG_PATH):
        print(f"[{datetime.now()}] No config file at {CONFIG_PATH}; headline rotation disabled.")
        return {"headlines": [], "selectors": DEFAULT_SELECTORS}
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception as e:
        print(f"[{datetime.now()}] Failed to read {CONFIG_PATH}: {e}")
        return {"headlines": [], "selectors": DEFAULT_SELECTORS}

    cfg.setdefault("headlines", [])
    cfg["selectors"] = {**DEFAULT_SELECTORS, **cfg.get("selectors", {})}
    return cfg


CONFIG = load_config()

# RESUME_PATH resolution order: explicit env var > config.json's "resume_path" > default.
RESUME_PATH = os.getenv("RESUME_PATH") or CONFIG.get("resume_path") or "/app/resume.pdf"


def ensure_resume() -> bool:
    if os.path.exists(RESUME_PATH):
        return True
    if not RESUME_URL:
        print(f"[{datetime.now()}] No resume at {RESUME_PATH} and RESUME_URL not set.")
        return False
    resume_url = RESUME_URL.strip()
    parsed_url = urlsplit(resume_url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        print(f"[{datetime.now()}] RESUME_URL must be a full absolute HTTP(S) URL.")
        return False
    try:
        resp = requests.get(resume_url, timeout=30, stream=True)
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "").lower()
        content = resp.content
        if content_type and "pdf" not in content_type:
            print(
                f"[{datetime.now()}] RESUME_URL returned {content_type}, not a PDF."
            )
            return False
        if len(content) > 10 * 1024 * 1024:
            print(f"[{datetime.now()}] Resume download exceeds the 10 MB limit.")
            return False
        if not content.startswith(b"%PDF-"):
            print(f"[{datetime.now()}] Downloaded resume is not a valid PDF file.")
            return False
        os.makedirs(os.path.dirname(RESUME_PATH), exist_ok=True)
        with open(RESUME_PATH, "wb") as f:
            f.write(content)
        print(f"[{datetime.now()}] Downloaded resume to {RESUME_PATH}.")
        return True
    except Exception as e:
        print(f"[{datetime.now()}] Failed to download resume: {e}")
        return False


def next_delay_seconds() -> float:
    base = REFRESH_INTERVAL_HOURS * 3600
    jitter = base * JITTER_FRACTION
    return random.uniform(base - jitter, base + jitter)


def build_driver():
    options = Options()
    options.binary_location = CHROME_BIN
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    service = Service(CHROMEDRIVER_PATH)
    return webdriver.Chrome(service=service, options=options)


def update_headline(driver, wait) -> bool:
    headlines = CONFIG.get("headlines") or []
    if not headlines:
        return False  # nothing configured, skip silently

    headline = random.choice(headlines)
    selectors = CONFIG["selectors"]
    try:
        edit_btn = wait.until(
            EC.element_to_be_clickable((By.XPATH, selectors["headline_edit_button"]))
        )
        edit_btn.click()
        time.sleep(2)

        textarea = wait.until(
            EC.presence_of_element_located((By.XPATH, selectors["headline_textarea"]))
        )
        textarea.clear()
        textarea.send_keys(headline)
        time.sleep(1)

        save_btn = wait.until(
            EC.element_to_be_clickable((By.XPATH, selectors["headline_save_button"]))
        )
        save_btn.click()
        time.sleep(2)

        print(f"[{datetime.now()}] Headline updated to: {headline[:60]}...")
        return True
    except Exception as e:
        print(f"[{datetime.now()}] Headline update skipped/failed: {e}")
        return False


def refresh_profile() -> bool:
    if not EMAIL or not PASSWORD:
        print(f"[{datetime.now()}] Missing NAUKRI_EMAIL / NAUKRI_PASSWORD env vars.")
        return False
    if not ensure_resume():
        return False

    driver = None
    step = "starting browser"
    try:
        driver = build_driver()
        wait = WebDriverWait(driver, 20)

        step = "opening Naukri login"
        driver.get("https://www.naukri.com/")
        login_btn = wait.until(EC.element_to_be_clickable((By.LINK_TEXT, "Login")))
        login_btn.click()

        step = "submitting login credentials"
        email_field = wait.until(
            EC.presence_of_element_located((By.XPATH, "//input[@type='text' or @name='email']"))
        )
        email_field.send_keys(EMAIL)
        driver.find_element(By.XPATH, "//input[@type='password']").send_keys(PASSWORD)
        driver.find_element(By.XPATH, "//button[contains(text(),'Login')]").click()
        time.sleep(5)

        step = "opening profile"
        driver.get("https://www.naukri.com/mnjuser/profile")
        time.sleep(5)
        if driver.find_elements(By.XPATH, "//input[@type='password']"):
            raise RuntimeError("Profile page still shows a login form; login may have failed.")

        step = "finding resume upload field"
        upload_input = wait.until(
            EC.presence_of_element_located((By.XPATH, "//input[@type='file']"))
        )
        step = "attaching resume"
        upload_input.send_keys(RESUME_PATH)
        selected_file = upload_input.get_attribute("value") or ""
        if os.path.basename(RESUME_PATH).lower() not in selected_file.lower():
            raise RuntimeError("Browser did not attach the expected resume file.")
        time.sleep(5)

        headlines = CONFIG.get("headlines") or []
        if headlines:
            step = "updating headline"
            if not update_headline(driver, wait):
                print(
                    f"[{datetime.now()}] Resume file was attached, but headline update failed."
                )
                return False

        print(
            f"[{datetime.now()}] Refresh flow completed: resume file was attached"
            " and submitted. Naukri's server-side acceptance was not verified."
        )
        return True
    except Exception as e:
        print(f"[{datetime.now()}] Refresh failed while {step}: {e}")
        return False
    finally:
        if driver is not None:
            driver.quit()


if __name__ == "__main__":
    if "--once" in sys.argv:
        # Single run — use this mode with Railway's Cron Job service type.
        ok = refresh_profile()
        sys.exit(0 if ok else 1)
    else:
        # Long-running loop — use this mode with a normal Railway worker service.
        while True:
            refresh_profile()
            delay = next_delay_seconds()
            print(f"[{datetime.now()}] Next refresh in {delay / 3600:.2f}h.")
            time.sleep(delay)
