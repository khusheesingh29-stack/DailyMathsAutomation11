# Daily Banking Maths Quiz (Vercel Cron)

Every day at **7:00 AM IST** (`01:30 UTC`), Vercel Cron calls `/api/cron`, generates 10 banking-exam maths questions with Gemini AI, and emails them to you automatically — even when your PC is off.

## Project Structure

- `vercel.json` — schedules `/api/cron` daily at `30 1 * * *` (7:00 AM IST).
- `api/cron.py` — Vercel Python Serverless Function endpoint (`/api/cron`).
- `quiz.py` — Gemini quiz generator + email sender (supports Gmail SMTP or Resend API).
- `public/index.html` — web dashboard to preview today's quiz or send a test email in one click.
- `requirements.txt` — Python dependencies (`markdown>=3.5`).

## Deploy to Vercel in 3 Minutes

### 1. Push or upload these files to your GitHub repo
Make sure your repo (`Mathsquizautomation`) has:
- `vercel.json`
- `requirements.txt`
- `quiz.py`
- `api/cron.py`
- `public/index.html`

### 2. Import the project in Vercel
1. Go to https://vercel.com/new and sign in with GitHub.
2. Click **Import** next to your `Mathsquizautomation` repository.
3. Leave **Framework Preset** as **Other** (default).

### 3. Add Environment Variables (before clicking Deploy)
Expand **Environment Variables** and add:

| Name | Value |
|---|---|
| `GEMINI_API_KEY` | Your Gemini API key from https://aistudio.google.com/api-keys |
| `TO_EMAIL` | Where the quiz should be emailed (e.g. `khushee.singh29@gmail.com`) |

Then add **either** Option A (Gmail) **or** Option B (Resend — easier if Gmail App Passwords give trouble):

- **Option A — Gmail App Password:**
  | Name | Value |
  |---|---|
  | `GMAIL_ADDRESS` | Your Gmail address |
  | `GMAIL_APP_PASSWORD` | 16-letter App Password from https://myaccount.google.com/apppasswords (not your regular Gmail password) |

- **Option B — Resend (no Gmail App Password needed, free 100 emails/day):**
  | Name | Value |
  |---|---|
  | `RESEND_API_KEY` | Free API key from https://resend.com/api-keys (sends to the email you signed up with on Resend) |

*(Optional)* Add `CRON_SECRET` (any random password) if you want `/api/cron` to require a secret; Vercel Cron sends it automatically.

4. Click **Deploy**!

### 4. Test it immediately
Once deployed, open your Vercel project URL (`https://<your-project>.vercel.app`):
- Click **Preview Quiz (No Email)** to test Gemini right in your browser.
- Click **Send Today's Quiz Email** to test email delivery immediately and see any exact error message right on screen.

## Notes
- Day 1 = 19 Dec 2026. Days 1–30 are Basic, days 31–60 Medium, and day 61 onwards High.
- On Vercel's free Hobby plan, daily cron jobs trigger within a window around the scheduled hour (`01:30 UTC` / `7:00 AM IST`).
