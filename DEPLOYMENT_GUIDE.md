# Deployment Guide: GitHub + Vercel

Complete step-by-step guide to deploy Swing Scanner AI to GitHub and Vercel.

## 📋 Prerequisites

- GitHub account (https://github.com)
- Vercel account (https://vercel.com)
- Git installed locally
- Python 3.9+
- OpenRouter API key (free at https://openrouter.ai)

## 🐙 Step 1: Prepare for GitHub

### 1.1 Initialize Git Repository (if not already done)

```bash
cd /path/to/swing-scanner
git init
git config user.name "Your Name"
git config user.email "your.email@example.com"
```

### 1.2 Add all files to staging

```bash
git add .
```

### 1.3 Create initial commit

```bash
git commit -m "Initial commit: Swing Scanner AI - Multi-factor swing trading engine"
```

### 1.4 Verify files are tracked

```bash
git status
# Should show "nothing to commit, working tree clean"

git log --oneline
# Should show your commit
```

## 🚀 Step 2: Create GitHub Repository

### 2.1 Create new repository on GitHub

1. Go to https://github.com/new
2. **Repository name:** `swing-scanner` (or your preferred name)
3. **Description:** "Swing trading scanner with multi-factor AI analysis - 72% backtested success rate"
4. **Visibility:** `Public` (for visibility) or `Private` (for privacy)
5. **Initialize:** Leave unchecked (we already have local repo)
6. Click **Create Repository**

### 2.2 Connect local repo to GitHub

```bash
git remote add origin https://github.com/YOUR_USERNAME/swing-scanner.git
git branch -M main
git push -u origin main
```

Replace `YOUR_USERNAME` with your actual GitHub username.

### 2.3 Verify push was successful

Visit `https://github.com/YOUR_USERNAME/swing-scanner` - you should see your code!

## 🔧 Step 3: Configure GitHub Secrets (for auto-deployment)

1. Go to your GitHub repo settings
2. Click **Secrets and variables** → **Actions**
3. Click **New repository secret**

Add these secrets:

```
Name: VERCEL_TOKEN
Value: <Your Vercel token>

Name: VERCEL_ORG_ID  
Value: <Your Vercel Organization ID>

Name: VERCEL_PROJECT_ID
Value: <Your Vercel Project ID>
```

### How to get Vercel credentials:

1. Go to https://vercel.com/settings/tokens
2. Create new token (copy it)
3. Go to https://vercel.com/dashboard/settings/team (for org ID)
4. Project ID is visible in Vercel dashboard

## 🌐 Step 4: Deploy to Vercel

### Option A: Deploy via Vercel Dashboard (Recommended)

1. Go to https://vercel.com/dashboard
2. Click **Add New** → **Project**
3. Select **Import Git Repository**
4. Choose your GitHub repo `swing-scanner`
5. Click **Import**

### Configure Project

1. **Framework:** Python
2. **Build Command:** (leave empty or `pip install -r requirements.txt`)
3. **Start Command:** (leave empty for serverless)
4. **Output Directory:** (leave empty)

### Add Environment Variables

In Vercel project settings, add:

```
OPENROUTER_API_KEY = your_api_key_here
OPENROUTER_MODEL = deepseek/deepseek-r1:free
```

5. Click **Deploy**
6. Wait for deployment to complete ✅

### Get Your Vercel URL

After deployment, Vercel will show you a URL like:
```
https://swing-scanner-123abc.vercel.app
```

### Option B: Deploy via Vercel CLI

```bash
# Install Vercel CLI
npm install -g vercel

# Deploy from project directory
vercel

# Follow the prompts and select your project

# For production deployment
vercel --prod
```

## ✅ Verification

### Test API Endpoints

```bash
# Test scan endpoint
curl https://your-project.vercel.app/api/scan?top=10&sector=IT

# Test stock endpoint  
curl https://your-project.vercel.app/api/stock?sym=INFY
```

### Test GitHub Actions

1. Make a test commit:
   ```bash
   echo "# Deployment test" >> DEPLOYMENT_LOG.md
   git add DEPLOYMENT_LOG.md
   git commit -m "Test GitHub Actions workflow"
   git push
   ```

2. Go to GitHub repo → **Actions** tab
3. You should see workflow running
4. If all checks pass ✅, auto-deployment to Vercel will trigger

## 📝 Continuous Deployment Setup

Your GitHub Actions workflow is now configured to:

1. ✅ Run tests on every push
2. ✅ Run linting checks  
3. ✅ Generate coverage reports
4. ✅ Auto-deploy to Vercel on successful merge to `main` branch

### Push to trigger deployment:

```bash
# Make changes
nano swing_scanner_LIVE.py

# Commit and push
git add -A
git commit -m "Feature: Add new scan parameter"
git push origin main

# Watch deployment at: https://vercel.com/dashboard
```

## 🔄 Update Deployment

To update your Vercel deployment:

```bash
# Make changes locally
# ... edit files ...

# Commit and push to GitHub
git add -A
git commit -m "Update: Improved scoring algorithm"
git push origin main

# Vercel automatically redeploys!
```

Or manually redeploy via Vercel dashboard:
1. Go to your Vercel project
2. Click **Redeploy**
3. Select **main** branch
4. Click **Redeploy**

## 🐛 Troubleshooting

### Deployment Failed

**Issue:** Build failed on Vercel

**Solution:**
```bash
# Test build locally
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
pip install -r swing-vercel/requirements.txt
```

### Git Push Rejected

**Issue:** "fatal: could not read Username for 'https://github.com'"

**Solution:**
```bash
# Set up GitHub SSH (recommended)
ssh-keygen -t ed25519 -C "your.email@example.com"
# Add public key to GitHub settings
git remote set-url origin git@github.com:YOUR_USERNAME/swing-scanner.git
git push -u origin main
```

### Vercel Build Error

**Issue:** Module not found errors

**Solution:**
1. Ensure `vercel.json` is correctly configured
2. Check `requirements.txt` has all dependencies
3. Verify Python version compatibility

### API 404 Errors

**Issue:** `/api/scan` endpoint returns 404

**Solution:**
1. Check `vercel.json` routes configuration
2. Ensure API files are in `swing-vercel/api/` folder
3. Verify file names match exactly: `scan.py`, `stock.py`

## 📊 Monitor Deployment

### Check Deployment Status

```bash
# View GitHub Actions logs
# https://github.com/YOUR_USERNAME/swing-scanner/actions

# View Vercel logs
# https://vercel.com/dashboard/YOUR_PROJECT/logs
```

### View Real-time Logs

Vercel Dashboard → Your Project → **Deployments** → Click latest → **Logs**

## 🔐 Security Best Practices

1. ✅ Never commit `.env` file
2. ✅ Use `.env.example` as template
3. ✅ Store API keys in Vercel secrets
4. ✅ Rotate API keys regularly
5. ✅ Use strong GitHub passwords
6. ✅ Enable 2FA on GitHub
7. ✅ Use deployment tokens, not personal tokens

## 📈 Next Steps

1. ✅ [x] Deploy to GitHub
2. ✅ [x] Deploy to Vercel
3. ⬜ Set up monitoring (Sentry, Datadog)
4. ⬜ Add database (MongoDB, PostgreSQL)
5. ⬜ Build web dashboard
6. ⬜ Add email notifications
7. ⬜ Create mobile app

## 🆘 Support

- **GitHub Issues:** Report bugs
- **Discussions:** Ask questions
- **Email:** your.email@example.com

---

**Deployment Guide Complete! 🎉**

Your Swing Scanner is now live:
- **GitHub:** `https://github.com/YOUR_USERNAME/swing-scanner`
- **Vercel:** `https://your-project.vercel.app`
- **API:** `https://your-project.vercel.app/api/scan`
