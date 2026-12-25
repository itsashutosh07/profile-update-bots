"""Enter the emailed OTP and wait for Naukri to accept it."""
import time

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from browser import visible_text
from gmail_otp_reader import get_otp_from_gmail
from results import FAILED, LOGIN_REFUSED, OTP_LATE, RATE_LIMITED, Result

# Usually 2-4s, but delays of 30s, 71s and over 90s were seen in December 2026
EMAIL_WAIT_SECONDS = 240
ACCEPT_WAIT_SECONDS = 45

VERIFY_BUTTONS = (
    "//*[contains(translate(., 'ENTER THE OTP', 'enter the otp'), 'enter the otp')]"
    "//button[contains(translate(normalize-space(.), 'VERIFY', 'verify'), 'verify')]",
    "//button[contains(translate(normalize-space(.), 'VERIFY', 'verify'), 'verify') "
    "and not(ancestor::*[contains(@class, 'header')])]",
)


def otp_boxes(driver):
    """Visible one-digit inputs, left to right."""
    return driver.execute_script(
        """
        return Array.from(document.querySelectorAll(
                "input[type='tel'][maxlength='1'], input[type='text'][maxlength='1']"))
            .filter(el => el.offsetParent !== null && el.getBoundingClientRect().width > 0)
            .sort((a, b) => {
                const p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
                return Math.abs(p.top - q.top) > 8 ? p.top - q.top : p.left - q.left;
            });
        """
    )


def set_digit(driver, box, digit):
    """Set a value the way React expects, so its state updates too."""
    driver.execute_script(
        """
        const [el, val] = arguments;
        el.focus();
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, val);
        el.dispatchEvent(new InputEvent('input',
            {bubbles: true, cancelable: true, data: val, inputType: 'insertText'}));
        el.dispatchEvent(new Event('change', {bubbles: true}));
        """,
        box,
        digit,
    )


def type_otp(driver, code):
    for i, digit in enumerate(code):
        box = otp_boxes(driver)[i]  # look the box up again each time: focus moves and React re-renders
        box.click()
        time.sleep(0.12)
        box.send_keys(Keys.BACKSPACE * 2)
        box.clear()
        set_digit(driver, box, digit)
        if box.get_attribute("value") != digit:
            box.send_keys(digit)
        time.sleep(0.2)


def has_wrong_digit(driver, code):
    values = [box.get_attribute("value") or "" for box in otp_boxes(driver)[:6]]
    return any(value and value != digit for value, digit in zip(values, code))


def enter_otp(driver, code):
    """Type the code, once more if the page interfered with the first try."""
    for attempt in (1, 2):
        try:
            type_otp(driver, code)
            if not has_wrong_digit(driver, code):
                return
            problem = "the boxes hold other digits"
        except Exception as e:
            problem = f"{type(e).__name__}: {e}"
        print(f"[OTP] Typing attempt {attempt} did not work ({problem})")
        time.sleep(2)
    raise Result(FAILED, "Could not type the OTP into Naukri's form", problem=problem)


def click_verify(driver):
    deadline = time.time() + 20
    while time.time() < deadline:
        for xpath in VERIFY_BUTTONS:
            for button in driver.find_elements(By.XPATH, xpath):
                if button.is_enabled() and "disabled" not in (button.get_attribute("class") or "").lower():
                    driver.execute_script(
                        "arguments[0].scrollIntoView({block: 'center'}); arguments[0].click();", button
                    )
                    print("[OTP] Verify clicked")
                    return
        time.sleep(0.5)
    raise Result(FAILED, "Naukri kept the Verify button disabled after the OTP was typed")


def pass_otp(driver, login_time, is_logged_in):
    """Read the OTP from Gmail and submit it. Returns once logged in, otherwise raises a Result."""
    print("[OTP] Waiting for the OTP email")
    try:
        mail = get_otp_from_gmail(
            sender_filter="naukri.com",
            max_wait_seconds=EMAIL_WAIT_SECONDS,
            min_received_after=login_time - 5,
            require_internal_date_after_ms=int(login_time * 1000) - 2000,
        )
    except Exception as e:
        raise Result(
            FAILED,
            "Could not read Gmail. If the problem mentions invalid_grant, create a new token with get_gmail_token.py",
            problem=f"{type(e).__name__}: {str(e)[:200]}",
        )
    if not mail:
        raise Result(OTP_LATE, f"Naukri's OTP email did not arrive within {EMAIL_WAIT_SECONDS} seconds")
    print(f"[OTP] Email arrived {mail['internal_date_ms'] / 1000 - login_time:.0f}s after login")

    enter_otp(driver, mail["otp"])
    time.sleep(1)
    click_verify(driver)
    deadline = time.time() + ACCEPT_WAIT_SECONDS
    while time.time() < deadline:
        if is_logged_in(driver):
            print("[OTP] Accepted")
            return
        time.sleep(1)

    text = visible_text(driver)
    if "max limit" in text:
        raise Result(RATE_LIMITED, "Naukri says its OTP limit is reached")
    if "otp expired" in text:
        raise Result(OTP_LATE, "The OTP had expired by the time its email arrived")
    # The error can fade from view while waiting, so look in the page source as well
    if "something went wrong" in text or (
        "invalid" not in text and "something went wrong" in driver.page_source.lower()
    ):
        raise Result(LOGIN_REFUSED, "Naukri answered a correct OTP with 'Oops! Something went wrong'")
    raise Result(FAILED, "Naukri did not accept the OTP", page_text=text[:300])
