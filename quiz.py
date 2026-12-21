"""Daily Banking Maths Quiz - generates a quiz with Gemini and emails it.

Environment variables (set in Vercel Project Settings -> Environment Variables):
  GEMINI_API_KEY      - Gemini API key from https://aistudio.google.com/api-keys
  TO_EMAIL            - recipient email address (defaults to GMAIL_ADDRESS if using Gmail)

Email delivery (configure ONE of these two options):
  Option A - Gmail SMTP:
    GMAIL_ADDRESS       - Gmail address that sends the email
    GMAIL_APP_PASSWORD  - 16-letter Gmail App Password (https://myaccount.google.com/apppasswords)

  Option B - Resend HTTPS API (optional alternative, no Gmail App Password needed):
    RESEND_API_KEY      - Free API key from https://resend.com/api-keys
    RESEND_FROM         - optional sender (defaults to "Daily Maths Quiz <onboarding@resend.dev>")

Optional:
  GEMINI_MODEL        - defaults to gemini-3.5-flash (falls back to gemini-3.5-flash-lite)
  CRON_SECRET         - optional secret to protect /api/cron on Vercel

Run `python quiz.py --dry-run` locally to print today's prompt without calling any API.
"""

import json
import os
import smtplib
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

IST = timezone(timedelta(hours=5, minutes=30))
START_DATE = date(2026, 12, 19)  # Day 1

DEFAULT_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3-flash-preview",
]


class QuizError(RuntimeError):
    """Raised when configuration, generation, or email delivery fails."""


def require_env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise QuizError(
            f"Missing or empty {name}. Add it in Vercel: "
            "Project Settings -> Environment Variables (then redeploy)."
        )
    return val


def level_for(day_no: int):
    if day_no <= 30:
        return "Basic", 15, (
            "BASIC: build fundamentals. Direct one- or two-step questions, small round "
            "numbers, simple series patterns, easy percentages/ratios/averages, factorable "
            "quadratics, very simple DI. Start very easy on day 1 and make it slightly "
            f"harder each day (today is day {day_no} of 30 in this level)."
        )
    if day_no <= 60:
        return "Medium", 12, (
            "MEDIUM: IBPS/SBI Clerk and PO prelims standard. Two- or three-step problems, "
            "approximation, mixed-pattern series, moderate DI. Get gradually harder "
            f"through the month (today is day {day_no - 30} of 30 in this level)."
        )
    return "High", 10, (
        "HIGH: SBI/IBPS PO mains and RBI Grade B standard. Multi-step and tricky "
        "problems, caselet/arithmetic DI, double-pattern series, data sufficiency, "
        "quantity I vs II comparisons. Keep it challenging."
    )


def build_prompt(today: date):
    day_no = max(1, (today - START_DATE).days + 1)
    level, minutes, level_desc = level_for(day_no)
    date_str = f"{today.day} {today.strftime('%B %Y')}"
    prompt = f"""Create today's Daily Banking Maths Quiz in Markdown.

DIFFICULTY: {level_desc}

CONTENT: 10 fresh quantitative aptitude questions for banking exam preparation
(IBPS PO/Clerk, SBI PO/Clerk, RBI Assistant/Grade B). Mix topics:
simplification/approximation, number series (missing or wrong number), quadratic
equations (compare x and y, standard 5 options), data interpretation (one small data
set with 2 questions), percentages, profit & loss, simple & compound interest, ratio &
proportion, averages/ages, time & work, time-speed-distance (boats/trains), mixtures &
alligation, probability/permutation. Use different topics and numbers from typical
textbook examples (seed: {today.isoformat()}). Each question has 5 options (A)-(E),
each option on its own line; spread the correct options across A-E.
Double-check every calculation so that exactly one option is correct.

FORMAT (output ONLY the Markdown, no code fences, no extra commentary):
# Daily Banking Maths Quiz - {date_str}
Day {day_no} | Level: {level} | Time: {minutes} minutes | 10 questions

(questions 1-10)

<br><br><br><br><br><br>

---

## ANSWERS & SOLUTIONS
(for each question: correct option and a short shortcut-style solution)
"""
    return prompt, date_str, day_no, level


def generate_quiz(prompt: str) -> tuple[str, str]:
    api_key = require_env("GEMINI_API_KEY")
    custom_model = os.environ.get("GEMINI_MODEL", "").strip()
    models = [custom_model] * 3 if custom_model else DEFAULT_MODELS
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9},
    }).encode()

    last_err = None
    for attempt, model in enumerate(models, start=1):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        })
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.load(resp)
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            if text.startswith("```"):
                text = text.strip("`").removeprefix("markdown").strip()
            if text:
                print(f"Generated quiz using {model}")
                return text, model
            last_err = RuntimeError(f"Empty response from {model}: {data}")
        except urllib.error.HTTPError as e:
            last_err = RuntimeError(f"HTTP {e.code} ({model}): {e.read().decode(errors='replace')}")
        except Exception as e:
            last_err = e
        print(f"Attempt {attempt} ({model}) failed: {last_err}", file=sys.stderr)
        if attempt < len(models):
            time.sleep(5 * attempt)
    raise QuizError(f"Could not generate quiz with Gemini: {last_err}")


def render_html(md_text: str) -> str:
    import markdown

    body_html = markdown.markdown(md_text, extensions=["tables"])
    return (
        "<html><body style='font-family:Arial,sans-serif;line-height:1.6;max-width:760px;"
        f"margin:0 auto;padding:16px;color:#111827'>{body_html}</body></html>"
    )


def _send_via_resend(subject: str, md_text: str, html_doc: str) -> tuple[str, str]:
    api_key = os.environ["RESEND_API_KEY"].strip()
    to_raw = require_env("TO_EMAIL").strip("\"' ")
    recipients = [a.strip() for a in to_raw.split(",") if a.strip()]
    sender = os.environ.get("RESEND_FROM", "").strip() or "Daily Maths Quiz <onboarding@resend.dev>"

    payload = json.dumps({
        "from": sender,
        "to": recipients,
        "subject": subject,
        "html": html_doc,
        "text": md_text,
    }).encode()
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "daily-banking-maths-quiz/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp_data = json.load(resp)
        print(f"Sent '{subject}' via Resend ({resp_data.get('id')}) to {', '.join(recipients)}")
        return ", ".join(recipients), "resend"
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise QuizError(f"Resend API error (HTTP {e.code}): {detail}") from e


def _send_via_gmail(subject: str, md_text: str, html_doc: str) -> tuple[str, str]:
    sender = require_env("GMAIL_ADDRESS").strip("\"' ")
    if "@" not in sender:
        sender = f"{sender}@gmail.com"
    password = "".join(require_env("GMAIL_APP_PASSWORD").strip("\"'").split())
    to = os.environ.get("TO_EMAIL", "").strip("\"' ") or sender
    recipients = [a.strip() for a in to.split(",") if a.strip()]

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg.attach(MIMEText(md_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_doc, "html", "utf-8"))
    raw_msg = msg.as_string()
    ctx = ssl.create_default_context()

    last_err = None
    for mode in ("ssl_465", "starttls_587"):
        try:
            if mode == "ssl_465":
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=30) as s:
                    s.ehlo()
                    s.login(sender, password)
                    s.sendmail(sender, recipients, raw_msg)
            else:
                with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
                    s.ehlo()
                    s.starttls(context=ctx)
                    s.ehlo()
                    s.login(sender, password)
                    s.sendmail(sender, recipients, raw_msg)
            print(f"Sent '{subject}' to {', '.join(recipients)} ({mode})")
            return ", ".join(recipients), f"gmail_{mode}"
        except smtplib.SMTPException as e:
            last_err = e
            print(f"SMTP attempt ({mode}) failed: {type(e).__name__}: {e}", file=sys.stderr)
            time.sleep(2)

    if len(password) != 16 or not password.isalpha():
        hint = (
            " GMAIL_APP_PASSWORD does not look like a 16-letter Gmail App Password. "
            "Your regular Gmail login password will not work — generate a 16-letter App Password "
            "at https://myaccount.google.com/apppasswords (requires 2-Step Verification), "
            "or set RESEND_API_KEY from https://resend.com instead."
        )
    else:
        hint = (
            " Check https://myaccount.google.com/notifications and click 'Yes, it was me' if Google "
            "blocked a new sign-in, and verify GMAIL_ADDRESS matches the account that created GMAIL_APP_PASSWORD."
        )
    raise QuizError(f"Could not send email via Gmail SMTP: {last_err}.{hint}")


def send_email(subject: str, md_text: str, html_doc: str | None = None) -> tuple[str, str]:
    html_doc = html_doc or render_html(md_text)
    if os.environ.get("RESEND_API_KEY", "").strip():
        return _send_via_resend(subject, md_text, html_doc)
    return _send_via_gmail(subject, md_text, html_doc)


def run_daily_quiz(send_mail: bool = True) -> dict:
    today = datetime.now(IST).date()
    prompt, date_str, day_no, level = build_prompt(today)
    subject = f"Daily Banking Maths Quiz - {today.strftime('%d %b %Y')}"
    quiz_md, used_model = generate_quiz(prompt)
    quiz_html = render_html(quiz_md)

    emailed_to = None
    delivery = "preview_only"
    if send_mail:
        emailed_to, delivery = send_email(subject, quiz_md, quiz_html)

    return {
        "ok": True,
        "subject": subject,
        "date": today.isoformat(),
        "date_label": date_str,
        "day": day_no,
        "level": level,
        "model": used_model,
        "emailed_to": emailed_to,
        "delivery": delivery,
        "quiz_markdown": quiz_md,
        "quiz_html": quiz_html,
    }


def main():
    today = datetime.now(IST).date()
    prompt, *_ = build_prompt(today)
    if "--dry-run" in sys.argv:
        print(prompt)
        return
    try:
        result = run_daily_quiz(send_mail="--no-email" not in sys.argv)
        with open("quiz.md", "w", encoding="utf-8") as f:
            f.write(result["quiz_markdown"])
    except QuizError as e:
        raise SystemExit(str(e)) from e


if __name__ == "__main__":
    main()
