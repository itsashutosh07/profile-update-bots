"""Save the resume headline and check that Naukri confirms it."""
import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from browser import is_visible
from results import FAILED, Result

PROFILE_URL = "https://www.naukri.com/mnjuser/profile"
SAVE_WAIT_SECONDS = 12
EDIT_ICON = "//span[text()='Resume headline']/following-sibling::span[contains(@class, 'edit')]"
SAVED_MESSAGE = "//*[contains(text(), 'successfully saved')]"


def save_headline(driver, headline, screenshot):
    """Edit and save once. Returns True if Naukri confirmed it, False if the form just closed."""
    wait = WebDriverWait(driver, 20)
    driver.get(PROFILE_URL)
    time.sleep(8)
    if "login" in driver.current_url.lower().split("?")[0]:
        raise Result(FAILED, "Naukri asked for a new login when opening the profile")

    wait.until(EC.element_to_be_clickable((By.XPATH, EDIT_ICON))).click()
    time.sleep(2)
    box = wait.until(EC.visibility_of_element_located((By.ID, "resumeHeadlineTxt")))
    box.click()
    time.sleep(1)
    box.clear()
    box.send_keys(headline)
    screenshot("3_headline_typed")
    time.sleep(2)
    wait.until(EC.element_to_be_clickable((By.XPATH, "//button[text()='Save']"))).click()

    deadline = time.time() + SAVE_WAIT_SECONDS
    while time.time() < deadline:
        if is_visible(driver, By.XPATH, SAVED_MESSAGE):
            time.sleep(2)
            return True
        time.sleep(0.5)
    if is_visible(driver, By.ID, "resumeHeadlineTxt"):
        raise RuntimeError("the form stayed open after clicking Save")
    return False


def update_headline(driver, headline, screenshot):
    """Saving needs no new login, so a glitch is worth one more try."""
    for attempt in (1, 2):
        try:
            confirmed = save_headline(driver, headline, screenshot)
            print(f"[HEADLINE] Saved ({'confirmed by Naukri' if confirmed else 'no confirmation message seen'})")
            return confirmed
        except Result:
            raise
        except Exception as e:
            problem = f"{type(e).__name__}: {str(e).strip().splitlines()[0] if str(e).strip() else ''}"
            print(f"[HEADLINE] Attempt {attempt} did not work ({problem})")
            screenshot(f"3_headline_problem_{attempt}")
    raise Result(FAILED, "Logged in, but could not save the headline", problem=problem, url=driver.current_url)
