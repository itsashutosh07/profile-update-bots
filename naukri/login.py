"""Log in to Naukri. Returns when logged in, otherwise raises a Result."""
import time

from selenium.webdriver.common.by import By

from browser import find_clickable, is_visible, visible_text
from captcha import find_captcha, looks_like_new_captcha
from otp import otp_boxes, pass_otp
from results import CAPTCHA_BLOCKED, FAILED, LOGIN_REFUSED, RATE_LIMITED, Result

LOGIN_URL = "https://www.naukri.com/nlogin/login"
PAGE_ATTEMPTS = 3
RESPONSE_WAIT_SECONDS = 30

LIMIT_TEXTS = (
    "max limit to generate otp",
    "reached max limit",
    "try after 24 hours",
    "too many otp requests",
    "otp limit exceeded",
)
LOGIN_LINKS = (
    (By.XPATH, "//a[contains(translate(., 'LOGINHERE', 'loginhere'), 'login here')]"),
    (By.XPATH, "//a[contains(@href, 'nlogin') or contains(@href, 'Login')]"),
)


def stop_if_captcha(driver, when):
    captcha = find_captcha(driver)
    if captcha:
        raise Result(CAPTCHA_BLOCKED, f"Naukri showed a CAPTCHA {when}", captcha=captcha)


def is_logged_in(driver):
    url = driver.current_url.lower().split("?")[0]
    return "login" not in url and ("mnjuser" in url or "homepage" in url)


def open_login_page(driver):
    for attempt in range(1, PAGE_ATTEMPTS + 1):
        print(f"[LOGIN] Opening the login page (attempt {attempt}/{PAGE_ATTEMPTS})")
        driver.get(LOGIN_URL)
        deadline = time.time() + 15
        while time.time() < deadline:
            time.sleep(1)
            if is_visible(driver, By.ID, "usernameField") and is_visible(driver, By.ID, "passwordField"):
                time.sleep(2)
                stop_if_captcha(driver, "on the login page")
                return
        stop_if_captcha(driver, "instead of the login page")
        if "access denied" in driver.title.lower():
            raise Result(LOGIN_REFUSED, "Naukri denied access from this GitHub machine")
        # Naukri sometimes serves an empty registration page that links to the login form
        try:
            find_clickable(driver, LOGIN_LINKS, "login link").click()
            time.sleep(5)
        except Exception:
            continue
        if is_visible(driver, By.ID, "usernameField"):
            return
    raise Result(FAILED, "Naukri's login form did not load", url=driver.current_url, title=driver.title)


def submit_password(driver, email, password):
    """Fill in the form and return the time it was submitted."""
    for selectors, value, name in (
        (((By.ID, "usernameField"), (By.CSS_SELECTOR, "input[placeholder*='Email']")), email, "email field"),
        (((By.ID, "passwordField"), (By.CSS_SELECTOR, "input[type='password']")), password, "password field"),
    ):
        field = find_clickable(driver, selectors, name)
        field.click()
        time.sleep(1)
        field.clear()
        field.send_keys(value)
    button = find_clickable(
        driver,
        (
            (By.XPATH, "//button[@type='submit' and contains(., 'Login')]"),
            (By.XPATH, "//button[@type='submit']"),
            (By.XPATH, "//button[normalize-space()='Login']"),
        ),
        "login button",
    )
    submitted = time.time()
    button.click()
    print("[LOGIN] Email and password submitted")
    return submitted


def log_in(driver, email, password, screenshot):
    open_login_page(driver)
    screenshot("1_login_page")
    submitted = submit_password(driver, email, password)

    time.sleep(5)
    deadline = submitted + RESPONSE_WAIT_SECONDS
    while time.time() < deadline:
        stop_if_captcha(driver, "after the password")
        text = visible_text(driver)
        if any(limit in text for limit in LIMIT_TEXTS):
            raise Result(RATE_LIMITED, "Naukri says its OTP limit is reached")
        if is_logged_in(driver):
            print("[LOGIN] Logged in without an OTP")
            return
        if len(otp_boxes(driver)) >= 6:
            time.sleep(2)
            screenshot("2_otp_form")
            pass_otp(driver, submitted, is_logged_in)
            return
        time.sleep(1)

    text = visible_text(driver)
    if "something went wrong" in text:
        raise Result(LOGIN_REFUSED, "Naukri answered the password with 'Something went wrong'")
    if looks_like_new_captcha(driver):
        raise Result(CAPTCHA_BLOCKED, "Naukri showed a new type of CAPTCHA", page_text=text[:300])
    raise Result(FAILED, "Naukri showed neither an OTP form nor a CAPTCHA after the password", page_text=text[:300])
