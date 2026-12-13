# Naukri Profile Auto-Refresh

Logs into Naukri, re-uploads your resume, and optionally rotates your headline
text once a day using a Railway Cron schedule.

## Setup (2 things to edit before deploying)

1. **`config.json`** — fill in:
   - `headlines`: 0 to keep headline unchanged, or 2+ real variants
   - `resume_path`: only needed for local runs; defaults to
     `/app/resume.pdf` for Railway

2. **Host your resume somewhere with a direct download link** (Google Drive
   "anyone with link" share converted to a direct-download URL, Dropbox,
   your own storage, etc.) — set `RESUME_URL` to the complete absolute URL,
   including `https://` (for example, `https://example.com/resume.pdf`).

No other code changes needed.

## Deploy to Railway

1. Push this repo to **your own GitHub** (must be public, or private with
   Railway's GitHub app granted access).
2. Click: **https://railway.app/new/github/YOUR_USERNAME/YOUR_REPO**
   (replace with your repo path once pushed — Railway opens a pre-filled
   deploy screen for it).
3. Railway auto-detects `railway.json` + `Dockerfile` — no build config needed.
4. Confirm the Railway service uses the Cron schedule from `railway.json`
   (`30 3 * * *`, daily at 09:00 IST / 03:30 UTC). Cron uses UTC; no public
   domain is needed.
5. Add these variables in the Railway dashboard:

   | Variable | Value |
   |---|---|
   | `NAUKRI_EMAIL` | your Naukri login email |
   | `NAUKRI_PASSWORD` | your Naukri password |
   | `RESUME_URL` | direct-download link to your resume PDF |

6. Deploy. The included Railway config runs the app once daily at **09:00 IST**
   (03:30 UTC). Check **Deployments → Logs** for
   `Refresh flow completed`.

The app verifies that the profile page is accessible and that the resume file
was attached in the browser. Naukri does not expose a stable confirmation that
the upload was accepted, so check the profile or Railway logs after the first
scheduled run. If headline variants are configured, a headline update failure
is reported as a failed run.

To change the run time, update `deploy.cronSchedule` in `railway.json` using a
UTC cron expression. The scheduled command is `python app.py --once`, so each
run exits after refreshing instead of staying alive as a worker. The
`REFRESH_INTERVAL_HOURS` and `JITTER_FRACTION` settings only apply when running
the app as a continuous worker (`python app.py`).

## First-run checklist and troubleshooting

- Trigger one run manually from Railway and confirm the account's profile shows
  the expected resume before relying on the daily schedule.
- If login fails or the app is redirected back to login, verify the credentials.
  If Naukri requests an OTP, CAPTCHA, or other verification, this unattended
  browser run cannot complete that step.
- If logs say the resume upload field or headline could not be found, Naukri may
  have changed its page. Update the corresponding XPath in `config.json` and
  test another one-shot run.
- `Refresh flow completed` means the browser attached and submitted the file;
  it does not prove that Naukri accepted it. Verify the profile after the run.
- If scheduled runs do not start, check Railway's Cron setting and the
  deployment logs. Cron expressions use UTC.

## Test locally first (recommended)

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in real values
python app.py --once
```

Comment out `--headless=new` in `build_driver()` in `app.py` while testing
locally so you can watch it run and fix any selector mismatches in
`config.json`'s `selectors` block if Naukri's DOM has changed.
