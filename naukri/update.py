"""Log in to Naukri and save the resume headline again, so the profile counts as updated today."""
import os
import sys
import traceback
from datetime import datetime

from dotenv import load_dotenv

from browser import start_browser
from headline import update_headline
from login import log_in
from results import FAILED, SUCCESS, Result, write_result

SETTINGS = ("NAUKRI_EMAIL", "NAUKRI_PASSWORD", "NAUKRI_HEADLINE")


def main():
    load_dotenv()
    folder = os.path.join("Logs Screenshot", datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    os.makedirs(folder, exist_ok=True)
    driver = None

    def screenshot(name):
        try:
            driver.save_screenshot(os.path.join(folder, f"{name}.png"))
        except Exception as e:
            print(f"[WARN] No screenshot for {name}: {type(e).__name__}")

    try:
        missing = [name for name in SETTINGS if not os.environ.get(name, "").strip()]
        if missing:
            raise Result(FAILED, f"Missing settings: {', '.join(missing)}")
        email, password, headline = (os.environ[name] for name in SETTINGS)
        driver = start_browser()
        log_in(driver, email, password, screenshot)
        confirmed = update_headline(driver, headline.strip(), screenshot)
        result = Result(SUCCESS, "Headline saved", save_confirmed=confirmed)
    except Result as known:
        result = known
    except Exception as e:
        traceback.print_exc()
        result = Result(FAILED, f"Unexpected {type(e).__name__}: {str(e).strip()[:300]}")

    if driver:
        screenshot("4_end")
    write_result(folder, result)
    if driver:
        try:
            driver.quit()
        except Exception as e:
            print(f"[WARN] Chrome did not close cleanly: {type(e).__name__}")
    return 1 if result.status == FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
