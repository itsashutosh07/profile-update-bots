"""Recognise Naukri's CAPTCHA. The bot never solves it; it only reports it."""
from selenium.webdriver.common.by import By

from browser import visible_text

# Matched against visible text only, so hidden widgets and page scripts do not count
MARKERS = (
    "select all images",
    "select all squares",
    "which shape does this image resemble",
    "select the appropriate option below",
    "verify you're human",
    "unusual traffic",
)
FRAME_MARKERS = ("api2/bframe", "hcaptcha.com/captcha")


def find_captcha(driver):
    """Return a short label when a CAPTCHA is on screen, else None."""
    text = visible_text(driver)
    for marker in MARKERS:
        if marker in text:
            return marker
    # Naukri's login page always embeds an invisible reCAPTCHA, so only large visible frames count
    try:
        for frame in driver.find_elements(By.TAG_NAME, "iframe"):
            source = (frame.get_attribute("src") or "").lower()
            if (
                any(marker in source for marker in FRAME_MARKERS)
                and frame.is_displayed()
                and frame.size["width"] >= 200
                and frame.size["height"] >= 150
            ):
                return "CAPTCHA frame"
    except Exception:
        pass  # page re-rendered while checking
    return None


def looks_like_new_captcha(driver):
    """
    Naukri's CAPTCHA types share one "Verify" button. Only meaningful on the login page
    after the OTP step is ruled out, because the OTP form has the same button.
    """
    return "verify" in visible_text(driver).split("\n")
