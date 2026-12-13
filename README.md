# Naukri Profile Auto-Refresh

Logs into Naukri, re-uploads your resume, and optionally rotates your headline
text once a day using a Railway Cron schedule.

## Setup (2 things to edit before deploying)

1. **`config.json`** — fill in:
   - `headlines`: 2+ headline variants (your real ones)
   - `resume_path`: only needed for local runs; ignored on Railway

2. **Host your resume somewhere with a direct download link** (Google Drive
   "anyone with link" share converted to a direct-download URL, Dropbox,
   your own storage, etc.) — set `RESUME_URL` to the complete absolute URL,
   including `https://` (for example, `https://example.com/resume.pdf`).

No other code changes needed.

## Deploy to Railway (1-click)

1. Push this repo to **your own GitHub** (must be public, or private with
   Railway's GitHub app granted access).
2. Click: **https://railway.app/new/github/YOUR_USERNAME/YOUR_REPO**
   (replace with your repo path once pushed — Railway opens a pre-filled
   deploy screen for it).
3. Railway auto-detects `railway.json` + `Dockerfile` — no build config needed.
4. Add these variables in the Railway dashboard before/after first deploy:

   | Variable | Value |
   |---|---|
   | `NAUKRI_EMAIL` | your Naukri login email |
   | `NAUKRI_PASSWORD` | your Naukri password |
   | `RESUME_URL` | direct-download link to your resume PDF |

5. Deploy. The included Railway config runs the app once daily at **09:00 IST**
   (03:30 UTC). Check **Deployments → Logs** for
   `Profile refreshed successfully.`

To change the run time, update `deploy.cronSchedule` in `railway.json` using a
UTC cron expression. The scheduled command is `python app.py --once`, so each
run exits after refreshing instead of staying alive as a worker. The
`REFRESH_INTERVAL_HOURS` and `JITTER_FRACTION` settings only apply when running
the app as a continuous worker (`python app.py`).

## Test locally first (recommended)

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in real values
python app.py --once
```

Comment out `--headless=new` in `build_driver()` in `app.py` while testing
locally so you can watch it run and fix any selector mismatches in
`config.json`'s `selectors` block if Naukri's DOM has changed.
