# gmail_digest.py
# Reads recent Gmail (IMAP, read-only), classifies with Google Gemini, emails you a digest.
# All times are IST (Asia/Kolkata).
import os, sys, re, json, time, imaplib, smtplib, logging, html
from email import message_from_bytes
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime, parseaddr
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from zoneinfo import ZoneInfo
from digest_template import build_html

# Force IST for logs / local time on the GitHub runner (which runs in UTC)
os.environ["TZ"] = "Asia/Kolkata"
if hasattr(time, "tzset"):
    time.tzset()

# ───────────── CONFIG ─────────────
GMAIL_ADDRESS   = os.environ.get("EMAIL_SENDER")       # your Gmail address
GMAIL_APP_PASS  = os.environ.get("EMAIL_PASSWORD")     # Gmail App Password
DIGEST_TO       = os.environ.get("EMAIL_RECEIVER") or GMAIL_ADDRESS
GEMINI_KEY      = os.environ.get("GEMINI_API_KEY")
MODEL           = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

LOOKBACK_HOURS  = int(os.environ.get("LOOKBACK_HOURS", "13"))  # 12h gap + 1h overlap
MAX_EMAILS      = int(os.environ.get("MAX_EMAILS", "80"))
BODY_CHARS      = 1200
BATCH_SIZE      = 30
DIGEST_PREFIX   = "📬 Email Digest"

# Optional: tell the AI what matters to you
MY_CONTEXT = os.environ.get(
    "MY_CONTEXT",
    "I run a software/product business. Clients, payments, invoices, deadlines, "
    "meetings, legal/bank/government mails and personal messages from real people are important. "
    "Newsletters, promotions, social notifications and automated alerts are usually not required.",
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("digest")


# ───────────── GMAIL READ ─────────────
def dh(value):
    try:
        return str(make_header(decode_header(value or "")))
    except Exception:
        return value or ""


def body_text(msg):
    plain, htm = "", ""
    parts = msg.walk() if msg.is_multipart() else [msg]
    for p in parts:
        if p.get_content_disposition() == "attachment":
            continue
        ctype = p.get_content_type()
        if ctype not in ("text/plain", "text/html"):
            continue
        try:
            payload = p.get_payload(decode=True) or b""
            txt = payload.decode(p.get_content_charset() or "utf-8", errors="replace")
        except Exception:
            continue
        if ctype == "text/plain" and not plain:
            plain = txt
        elif ctype == "text/html" and not htm:
            htm = txt
    text = plain or re.sub(r"<(script|style).*?</\1>", " ", htm, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()[:BODY_CHARS]


def fetch_recent_emails():
    log.info("Connecting to Gmail IMAP...")
    M = imaplib.IMAP4_SSL("imap.gmail.com")
    M.login(GMAIL_ADDRESS, GMAIL_APP_PASS)
    M.select("INBOX", readonly=True)  # readonly: never marks mail as read

    since_epoch = int(time.time()) - LOOKBACK_HOURS * 3600
    typ, data = M.search(None, "X-GM-RAW", f'"after:{since_epoch} in:inbox -category:promotions"')
    ids = data[0].split() if typ == "OK" and data and data[0] else []
    log.info(f"Found {len(ids)} emails in last {LOOKBACK_HOURS}h (promotions tab excluded)")
    ids = ids[-MAX_EMAILS:]

    emails = []
    for i in ids:
        typ, msg_data = M.fetch(i, "(BODY.PEEK[])")
        if typ != "OK" or not msg_data or not msg_data[0]:
            continue
        msg = message_from_bytes(msg_data[0][1])
        subject = dh(msg.get("Subject"))
        if subject.startswith(DIGEST_PREFIX):
            continue  # skip our own digests
        name, addr = parseaddr(dh(msg.get("From")))
        try:
            date = parsedate_to_datetime(msg.get("Date")).astimezone(ZoneInfo("Asia/Kolkata"))
            date_s = date.strftime("%d %b, %I:%M %p").replace(" 0"," ") + " IST"
        except Exception:
            date_s = ""
        mid = (msg.get("Message-ID") or "").strip()
        emails.append({
            "id": len(emails) + 1,
            "from": f"{name} <{addr}>" if name else addr,
            "subject": subject or "(no subject)",
            "date": date_s,
            "snippet": body_text(msg),
            "link": "https://mail.google.com/mail/u/0/#search/" + quote(f"rfc822msgid:{mid}") if mid else "",
        })
    M.logout()
    return emails


# ───────────── GEMINI CLASSIFY ─────────────
SYSTEM = f"""You triage a person's inbox. Context about them: {MY_CONTEXT}

Classify EVERY email into exactly one category:
- "important": needs attention soon or contains key info (clients, money, deadlines, security, legal, people who need an answer).
- "follow_up": not urgent, but needs a reply/action/follow-up at some point, or is worth tracking.
- "not_required": newsletters, promos, automated notifications, FYIs needing nothing.

Respond with ONLY a JSON array, no prose, no code fences. One object per email:
{{"id": <int>, "category": "important|follow_up|not_required", "reason": "<max 12 words>", "action": "<max 10 words suggested next step, or empty>"}}"""


def classify(emails):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    headers = {"x-goog-api-key": GEMINI_KEY, "Content-Type": "application/json"}
    results = {}
    for start in range(0, len(emails), BATCH_SIZE):
        batch = emails[start:start + BATCH_SIZE]
        payload = "\n\n".join(
            f"[{e['id']}] From: {e['from']}\nDate: {e['date']}\nSubject: {e['subject']}\nBody: {e['snippet']}"
            for e in batch
        )
        body = {
            "systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": payload}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 8192,
                "responseMimeType": "application/json",
            },
        }
        for attempt in range(4):
            try:
                resp = requests.post(url, headers=headers, json=body, timeout=90)
                if resp.status_code in (429, 500, 503):
                    wait = 20 * (attempt + 1)
                    log.warning(f"Gemini {resp.status_code}, retrying in {wait}s")
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                parts = resp.json()["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts)
                text = text[text.index("["): text.rindex("]") + 1]
                for r in json.loads(text):
                    results[int(r["id"])] = r
                break
            except Exception as ex:
                log.warning(f"Classify attempt {attempt + 1} failed: {ex}")
                time.sleep(5)
        time.sleep(2)  # be gentle with free-tier rate limits
    return results


# ───────────── DIGEST EMAIL ─────────────
def send_email(subject, html_body):
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, GMAIL_ADDRESS, DIGEST_TO
    msg.attach(MIMEText(html_body, "html"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(GMAIL_ADDRESS, GMAIL_APP_PASS)
        s.sendmail(GMAIL_ADDRESS, DIGEST_TO, msg.as_string())
    log.info(f"Digest sent to {DIGEST_TO}")


# ───────────── MAIN ─────────────
def main():
    missing = [n for n, v in [("EMAIL_SENDER", GMAIL_ADDRESS), ("EMAIL_PASSWORD", GMAIL_APP_PASS),
                              ("GEMINI_API_KEY", GEMINI_KEY)] if not v]
    if missing:
        log.error(f"Missing secrets: {missing}")
        sys.exit(1)

    try:
        emails = fetch_recent_emails()
        if not emails:
            send_email(f"{DIGEST_PREFIX} — all clear", build_html([], {}, LOOKBACK_HOURS))
            return
        results = classify(emails)
        important = sum(1 for r in results.values() if r.get("category") == "important")
        subject = f"{DIGEST_PREFIX} — {important} important, {len(emails)} total"
        send_email(subject, build_html(emails, results, LOOKBACK_HOURS))
    except imaplib.IMAP4.error as ex:
        log.error(f"IMAP error: {ex}")
        send_email("❌ Email Digest FAILED", f"<p>Gmail login/IMAP error: {html.escape(str(ex))}</p>")
        sys.exit(1)
    except Exception as ex:
        log.error(f"Failed: {ex}")
        try:
            send_email("❌ Email Digest FAILED", f"<p>{html.escape(str(ex))}</p>")
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
