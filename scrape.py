"""Daily fetch: participants from Agorize, funds from a Power Automate email -> data.json.
A source that fails, isn't set up, or returns nothing keeps its old value in data.json."""
import email, imaplib, json, os, re, sys
from datetime import datetime, timezone
from email.header import decode_header, make_header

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


SUBJECT = "LKYGBPC funds:"


def funds_from_subject(subject):
    """'RE: LKYGBPC funds: 45,000' -> 45000 ; anything else -> None"""
    _, sep, rest = subject.partition(SUBJECT)
    return parse_number(rest) if sep else None


def email_funds():
    # Power Automate emails "LKYGBPC funds: <total>" daily from MAIL_FROM to this Gmail inbox.
    # No new email -> latest one is re-read -> same number, nothing changes.
    sender = env("MAIL_FROM")
    if not sender:
        raise ValueError("MAIL_FROM is not set (GitHub > Settings > Secrets and variables > Actions > Variables)")
    with imaplib.IMAP4_SSL("imap.gmail.com") as m:
        m.login(env("MAIL_USER"), env("MAIL_APP_PASSWORD"))
        m.select("INBOX", readonly=True)
        typ, ids = m.search(None, "FROM", f'"{sender}"')
        if typ != "OK":
            raise ValueError(f"Gmail search failed: {ids}")
        for msg_id in reversed(ids[0].split()[-20:]):  # newest first, last 20 emails from sender
            _, parts = m.fetch(msg_id, "(BODY.PEEK[HEADER])")
            subject = str(make_header(decode_header(email.message_from_bytes(parts[0][1])["Subject"] or "")))
            value = funds_from_subject(subject)
            if value is not None:
                return value
    raise ValueError(f"no email from {sender} with subject '{SUBJECT} <number>' in the inbox (check Spam)")


SOURCES = (  # key, fetch, env var that must be set for the source to run
    ("participants", agorise_participants, "AGORISE_LOGIN_URL"),
    ("funds", email_funds, "MAIL_USER"),
)


def main():
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    failed = False
    for key, fetch, required in SOURCES:
        if not env(required):
            print(f"{key}: not set up yet, keeping {data.get(key)}")
            continue
        try:
            value = fetch()
            if value is None:
                raise ValueError("no number found")
            if value != data.get(key):  # "updated" = when the number last changed
                data[key] = value
                data[key + "_updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            print(f"{key}: {value}")
        except Exception as e:  # keep the old value, but make the run show red
            failed = True
            print(f"{key}: FAILED, keeping {data.get(key)} ({e})", file=sys.stderr)
    with open(DATA, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        assert parse_number("₹1,23,456.50 raised") == 123456.5
        assert parse_number("312 participants") == 312
        assert parse_number(45000.0) == 45000
        assert parse_number("") is None and parse_number(None) is None
        assert funds_from_subject("LKYGBPC funds: 45,000") == 45000
        assert funds_from_subject("RE: LKYGBPC funds: 1234.5") == 1234.5
        assert funds_from_subject("LKYGBPC funds:") is None
        assert funds_from_subject("Lunch at 12") is None
        print("ok")
    else:
        main()
