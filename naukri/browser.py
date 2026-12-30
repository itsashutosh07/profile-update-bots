"""Chrome setup and small page helpers."""
import os
import re
import subprocess

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager


def chrome_version():
    for binary in ("google-chrome", "google-chrome-stable", "chromium-browser", "chromium"):
        try:
            output = subprocess.check_output([binary, "--version"], text=True, stderr=subprocess.STDOUT)
        except (OSError, subprocess.SubprocessError):
            continue
        match = re.search(r"\d+\.\d+\.\d+\.\d+", output)
        if match:
            return match.group(0)
    return "131.0.0.0"


def start_browser():
    version = chrome_version()
    print(f"[INFO] Chrome {version}")
    user_agent = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        f"(KHTML, like Gecko) Chrome/{version} Safari/537.36"
    )
    options = Options()
    if os.environ.get("HEADLESS", "false").lower() == "true":
        options.add_argument("--headless=new")
    for argument in (
        "--disable-blink-features=AutomationControlled",
        "--disable-gpu",
        "--window-size=1920,1080",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        f"--user-agent={user_agent}",
        "--lang=en-US,en",
    ):
        options.add_argument(argument)
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_experimental_option(
        "prefs", {"credentials_enable_service": False, "profile.password_manager_enabled": False}
    )
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    driver.execute_cdp_cmd("Network.setUserAgentOverride", {"userAgent": user_agent})
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return driver


def visible_text(driver):
    """Text a person would see, lower case. Hidden elements and typed values are not included."""
    try:
        return driver.find_element(By.TAG_NAME, "body").text.lower()
    except Exception:
        return ""


def is_visible(driver, by, value):
    try:
        return any(element.is_displayed() for element in driver.find_elements(by, value))
    except Exception:
        return False  # page re-rendered while checking


def find_clickable(driver, selectors, description):
    """Return the first clickable element among several (by, value) selectors."""
    for by, value in selectors:
        try:
            return WebDriverWait(driver, 5).until(EC.element_to_be_clickable((by, value)))
        except Exception:
            continue
    raise RuntimeError(f"Could not find the {description}")
