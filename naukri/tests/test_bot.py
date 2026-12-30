"""
Run the real bot in headless Chrome against a fake Naukri site, once per possible result.
No Naukri account, Gmail or internet login is used.

    python naukri/tests/test_bot.py
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ProcessPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

NAUKRI = Path(__file__).resolve().parents[1]
REPO = NAUKRI.parent
sys.path.insert(0, str(NAUKRI))

OTP = "407512"
PASSWORD = " pass word1 "  # spaces must survive

LOGIN_PAGE = """<title>Jobseeker's Login</title><div id=app><h2>Login</h2>
<input id=usernameField placeholder="Enter Email ID"><input id=passwordField type=password>
<button type=submit onclick="submitted()">Login</button></div><div id=extra></div>
<p style="display:none">Which shape does this image resemble?</p>
<script>
const S = "%s", app = document.getElementById('app'), extra = document.getElementById('extra');
const go = () => location.href = '/mnjuser/homepage';
const captcha = t => extra.innerHTML = `<div style="width:500px;height:400px"><h3>${t}</h3><button>VERIFY</button></div>`;
function submitted() {
  if (document.getElementById('passwordField').value !== "%s") return extra.innerText = 'Invalid details. Check your password';
  setTimeout(() => {
    if (S === 'captcha_images') return captcha('Select all images that contain<br>Truck');
    if (S === 'captcha_shape') return captcha('Which shape does this image resemble?<br>Select the appropriate option below');
    if (S === 'captcha_new') return captcha('Rotate the animal');
    if (S === 'limit') return extra.innerText = 'You have reached max limit to generate OTP';
    if (S === 'oops_password') return extra.innerText = 'Oops! Something went wrong';
    if (S === 'silent') return;
    if (S === 'no_otp') return go();
    app.innerHTML = '<div><p>Enter the OTP sent to your email</p>' +
      '<input type=tel maxlength=1>'.repeat(6) + '<button disabled id=v onclick="verify()">Verify</button></div>';
    const boxes = [...document.querySelectorAll('input')];
    boxes.forEach((b, i) => b.addEventListener('input', () => {
      if (b.value && boxes[i + 1]) boxes[i + 1].focus();
      document.getElementById('v').disabled = !boxes.every(x => x.value);
    }));
  }, 1500);
}
function verify() {
  const code = [...document.querySelectorAll('input')].map(x => x.value).join('');
  if (S === 'oops_otp') return extra.innerText = 'Oops! Something went wrong';
  if (code !== "%s") return extra.innerText = 'Invalid OTP';
  setTimeout(go, 700);
}
</script>"""

PROFILE_PAGE = """<title>Profile</title><div><span>Resume headline</span><span class="edit icon" onclick="edit()">edit</span></div>
<div id=form></div><script>
const S = "%s", form = document.getElementById('form');
function edit() { form.innerHTML = '<textarea id=resumeHeadlineTxt>old</textarea><button onclick="save()">Save</button>'; }
function save() {
  if (S === 'save_fails') return;
  if (S === 'save_fails_once' && !sessionStorage.tried) { sessionStorage.tried = 1; return; }
  const text = document.getElementById('resumeHeadlineTxt').value;
  fetch('/saved?' + encodeURIComponent(text));
  form.innerHTML = S === 'save_no_message' ? '' : '<p>Success</p><p>Resume Headline has been successfully saved.</p>';
}
</script>"""

# scenario: (expected status, text expected in the message or details)
SCENARIOS = {
    "normal": ("SUCCESS", '"save_confirmed": true'),
    "no_otp": ("SUCCESS", '"save_confirmed": true'),
    "save_no_message": ("SUCCESS", '"save_confirmed": false'),
    "save_fails_once": ("SUCCESS", '"save_confirmed": true'),
    "register_page": ("SUCCESS", '"save_confirmed": true'),
    "limit": ("RATE_LIMITED", "OTP limit"),
    "captcha_images": ("CAPTCHA_BLOCKED", "select all images"),
    "captcha_shape": ("CAPTCHA_BLOCKED", "which shape"),
    "captcha_new": ("CAPTCHA_BLOCKED", "rotate the animal"),
    "oops_otp": ("LOGIN_REFUSED", "correct OTP"),
    "oops_password": ("LOGIN_REFUSED", "password"),
    "access_denied": ("LOGIN_REFUSED", "denied"),
    "email_late": ("OTP_LATE", "did not arrive"),
    "gmail_broken": ("FAILED", "get_gmail_token.py"),
    "wrong_otp": ("FAILED", "invalid otp"),
    "wrong_password": ("FAILED", "invalid details"),
    "silent": ("FAILED", "neither"),
    "save_fails": ("FAILED", "stayed open"),
    "missing_settings": ("FAILED", "NAUKRI_HEADLINE"),
}


def run_scenario(name):
    """Runs in its own process, so patches and settings cannot leak between scenarios."""
    saved = []

    class Site(BaseHTTPRequestHandler):
        shown = 0

        def log_message(self, *args):
            pass

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/saved":
                saved.append(self.path)
                body = ""
            elif path == "/nlogin/login":
                Site.shown += 1
                if name == "access_denied":
                    body = "<title>Access Denied</title>You don't have permission"
                elif name == "register_page" and Site.shown == 1:
                    body = '<title>Register on Naukri</title>Already registered? <a href="/nlogin/login">Login here</a>'
                else:
                    body = LOGIN_PAGE % (name, PASSWORD, OTP)
            elif path == "/mnjuser/profile":
                body = PROFILE_PAGE % name
            else:
                body = "<title>Home</title>Home"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    site = f"http://127.0.0.1:{server.server_port}"

    os.chdir(tempfile.mkdtemp())
    os.environ.update(
        HEADLESS="true",
        NAUKRI_EMAIL="someone@example.com",
        NAUKRI_PASSWORD="nope" if name == "wrong_password" else PASSWORD,
        NAUKRI_HEADLINE="" if name == "missing_settings" else "Backend Engineer, Java",
    )
    import headline, login, otp, update

    def fake_gmail(**kwargs):
        if name == "email_late":
            return None
        if name == "gmail_broken":
            raise RuntimeError("invalid_grant: Token has been expired or revoked")
        code = "111111" if name == "wrong_otp" else OTP
        return {"otp": code, "internal_date_ms": time.time() * 1000}

    real_sleep = time.sleep
    time.sleep = lambda seconds: real_sleep(seconds * 0.3)
    login.LOGIN_URL = f"{site}/nlogin/login"
    login.RESPONSE_WAIT_SECONDS = 6
    headline.PROFILE_URL = f"{site}/mnjuser/profile"
    headline.SAVE_WAIT_SECONDS = 3
    otp.ACCEPT_WAIT_SECONDS = 4
    otp.get_otp_from_gmail = fake_gmail

    log = io.StringIO()
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        code = update.main()
    server.shutdown()
    data = json.loads(next(Path("Logs Screenshot").glob("*/run_status.json")).read_text())
    return name, code, data, len(saved), log.getvalue()


class BotResults(unittest.TestCase):
    def test_every_result(self):
        wanted = os.environ.get("SCENARIO")
        names = [wanted] if wanted else list(SCENARIOS)
        with ProcessPoolExecutor(4) as pool:
            for name, code, data, saves, log in pool.map(run_scenario, names):
                status, text = SCENARIOS[name]
                with self.subTest(name):
                    print(f"{name:18} -> {data['status']:16} {data['message']}")
                    self.assertEqual(data["status"], status, log)
                    self.assertIn(text.lower(), json.dumps(data).lower(), log)
                    self.assertEqual(code, 1 if status == "FAILED" else 0)
                    self.assertEqual(saves, 1 if status == "SUCCESS" else 0)
                    self.assertNotIn(OTP, log, "the OTP must not be printed")

    def test_results_are_known_everywhere(self):
        """results.py, the workflow markers and the dashboard must list the same results."""
        source = (NAUKRI / "results.py").read_text()
        results = set(re.findall(r'^([A-Z_]+) = "\1"', source, re.M))
        workflow = (REPO / ".github/workflows/naukri-profile-update-reusable.yml").read_text()
        markers = dict(re.findall(r"- name: (.+)\n\s+if: always\(\) && env\.BOT_STATUS == '(\w+)'", workflow))
        dashboard = (REPO / "dashboard/index.html").read_text()
        table = dashboard[dashboard.index("const RESULTS = {"):]
        shown = dict(re.findall(r"^ {12}([A-Z_]+): \{\n\s+marker: (?:'([^']+)'|null)", table, re.M))
        self.assertEqual({v: k for k, v in markers.items()} | {"FAILED": ""}, shown)
        self.assertEqual(results, set(shown))


if __name__ == "__main__":
    unittest.main()
