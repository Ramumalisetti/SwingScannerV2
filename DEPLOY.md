# Deploying the SMC Scanner to GitHub Pages

End result: a public URL like `https://YOUR_USERNAME.github.io/smc-scanner/`
that auto-refreshes every weekday at 4:00 PM IST with the latest scan.

Total time: ~15 minutes. One-time setup.

---

## Step 1 — Install Git for Windows (skip if already installed)

Download from <https://git-scm.com/download/win> and run the installer with the
default options.  Verify by opening Command Prompt and running:

```
git --version
```

You should see something like `git version 2.45.0`.

---

## Step 2 — Create a GitHub account (skip if you have one)

Sign up at <https://github.com/join>.  Free plan is enough.

---

## Step 3 — Create an empty repo on GitHub

1. Click the **+** in the top-right of github.com → **New repository**
2. Name it: `smc-scanner` (or anything you like)
3. Visibility: **Public** (required for free GitHub Pages) or Private (works on
   paid plans)
4. **Do NOT** check "Add README", "Add .gitignore", or "Add license" — we have
   our own files
5. Click **Create repository**

You'll land on a page that shows `git remote add origin ...` commands. Keep
that page open — you'll copy from it in Step 4.

---

## Step 4 — Push this folder to the new repo

Open Command Prompt **inside** `C:\Users\RamaraoMalisetti\Downloads\smc`:

```
cd C:\Users\RamaraoMalisetti\Downloads\smc
git init
git add .
git commit -m "Initial commit: SMC scanner"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/smc-scanner.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your actual GitHub handle.

GitHub will prompt you to log in the first time.  Use a **Personal Access
Token** (PAT) as the password — get one at
<https://github.com/settings/tokens> → "Generate new token (classic)" →
check the `repo` scope → copy the token and paste it when git asks for a
password.

---

## Step 5 — Enable GitHub Pages

1. In your repo on github.com, go to **Settings** → **Pages** (left sidebar)
2. Under **Source**, choose **GitHub Actions** (NOT "Deploy from a branch")
3. Save.  That's it — no other settings needed.

---

## Step 6 — Run the workflow once manually (don't wait until tomorrow)

1. In your repo, click the **Actions** tab
2. On the left, click **Daily SMC Scan**
3. Click **Run workflow** → **Run workflow** (the green button)
4. Wait ~3–5 minutes.  When the workflow shows a green check, your dashboard
   is live.

Find your URL:
- Go to **Settings** → **Pages**
- The URL is shown at the top, e.g.
  `https://your-username.github.io/smc-scanner/`

Bookmark it on your phone.

---

## What happens next

- Every weekday at 4:00 PM IST, GitHub will run the scanner automatically
  and publish a fresh dashboard to the same URL.
- You don't need your PC on.  GitHub does the work.
- To trigger a fresh scan on demand, repeat Step 6.

---

## Customizing

| Want to … | Edit this file |
|---|---|
| Change the watchlist | `nifty_watchlist.txt` (commit + push the change) |
| Change the schedule (e.g. 9:30 AM IST premarket) | `.github/workflows/daily-scan.yml` → `cron:` line.  Cron is in **UTC**.  9:30 AM IST = `00 04 * * 1-5`. |
| Add weekend scans | change `1-5` to `*` in the cron line |
| Tune signal weights / thresholds | `smc_scanner/config.py` |

After editing, commit and push:

```
git add .
git commit -m "describe your change"
git push
```

The next scheduled run (or a manual run) will use your changes.

---

## Troubleshooting

**"Workflow failed" on the Actions page** — click into the failed run and read
the red step.  99% of the time it's:

- A symbol in `nifty_watchlist.txt` was renamed/delisted on Yahoo.  Look for
  warning lines like `scan_one(SYMBOL.NS) failed: ...` and remove that
  symbol from the file.  The scanner doesn't crash on individual failures,
  it just warns — but if Yahoo throttles too aggressively you may see a
  long stretch of warnings.  Increase `--sleep 0.4` to `--sleep 0.8` in the
  workflow file.

**Pages URL shows 404** — usually means the workflow hasn't completed yet,
or Pages source wasn't set to "GitHub Actions" in Step 5.  Re-check both.

**"git push" asks for password forever** — GitHub disabled password auth.
Use a Personal Access Token (see Step 4).

---

## Privacy note

If your watchlist or any config is sensitive, set the repo to **Private** and
upgrade to a paid GitHub plan — Pages on private repos requires Pro or higher.
For a public watchlist of NSE F&O names, a public repo is fine.
