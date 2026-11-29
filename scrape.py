"""Daily fetch: participants from Agorise, funds from OneDrive Excel -> data.json.
A source that fails or returns nothing keeps its old value in data.json."""
import io, json, os, re, sys, urllib.request
from datetime import datetime, timezone

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")
env = os.environ.get


def parse_number(text):
    """'₹1,23,456.50 raised' -> 123456.5 ; '' -> None"""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(text or ""))
    if not m:
        return None
    n = float(m.group().replace(",", ""))
    return int(n) if n.is_integer() else n


def agorise_participants():
    # ponytail: generic login form selectors; set AGORISE_*_SELECTOR once we see the real page.
    # Breaks on 2FA/CAPTCHA or a redesign -> job goes red, page keeps old number.
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        page.goto(env("AGORISE_LOGIN_URL"))
        page.fill(env("AGORISE_EMAIL_SELECTOR", "input[type=email]"), env("AGORISE_EMAIL"))
        page.fill(env("AGORISE_PASSWORD_SELECTOR", "input[type=password]"), env("AGORISE_PASSWORD"))
        page.keyboard.press("Enter")
        page.wait_for_load_state("networkidle")
        if env("AGORISE_COUNT_URL"):
            page.goto(env("AGORISE_COUNT_URL"))
        return parse_number(page.locator(env("AGORISE_COUNT_SELECTOR")).first.inner_text(timeout=30000))


def excel_funds():
    # SharePoint "Anyone with the link can view" share link + download=1 -> the .xlsx itself.
    # ponytail: needs anonymous links allowed by the org; else Graph app registration.
    import openpyxl
    link = env("EXCEL_SHARE_LINK")
    url = link + ("&" if "?" in link else "?") + "download=1"
    with urllib.request.urlopen(url, timeout=60) as r:
        body = r.read()
    if not body.startswith(b"PK"):  # got a sign-in page instead of an xlsx
        raise ValueError("share link didn't return an Excel file (org may block anonymous links)")
    wb = openpyxl.load_workbook(io.BytesIO(body), data_only=True)
    ws = wb[env("EXCEL_SHEET")] if env("EXCEL_SHEET") else wb.active
    return parse_number(ws[env("EXCEL_CELL", "B2")].value)


def main():
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    failed = False
    for key, fetch in (("participants", agorise_participants), ("funds", excel_funds)):
        try:
            value = fetch()
            if value is None:
                raise ValueError("no number found")
            data[key] = value
            data[key + "_updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            print(f"{key}: {value}")
        except Exception as e:  # keep the old value, but make the run show red
            failed = True
            print(f"{key}: FAILED, keeping {data.get(key)} ({e})", file=sys.stderr)
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        assert parse_number("₹1,23,456.50 raised") == 123456.5
        assert parse_number("312 participants") == 312
        assert parse_number(45000.0) == 45000
        assert parse_number("") is None and parse_number(None) is None
        print("ok")
    else:
        main()
