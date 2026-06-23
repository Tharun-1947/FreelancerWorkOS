# 🚀 WorkOS – Railway Deployment Guide

## Step 1 — Push to GitHub

```bash
cd workos_project

# Initialize git (if not done already)
git init
git add .
git commit -m "Initial commit – WorkOS ready for Railway"

# Create repo on github.com, then:
git remote add origin https://github.com/YOUR_USERNAME/workos.git
git branch -M main
git push -u origin main
```

---

## Step 2 — Deploy on Railway

1. Go to **railway.app** → Sign in with GitHub
2. Click **New Project** → **Deploy from GitHub repo**
3. Select your **workos** repository
4. Railway auto-detects Python/Django — click **Deploy**

---

## Step 3 — Set Environment Variables

In Railway dashboard → your project → **Variables** tab, add:

| Variable | Value |
|---|---|
| `SECRET_KEY` | Run `python generate_secret.py` and paste the output |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | `yourapp.up.railway.app` (Railway gives you this URL) |

> To generate SECRET_KEY locally:
> ```bash
> python manage.py shell -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
> ```

---

## Step 4 — Verify Deployment

Railway automatically runs on deploy:
```
python manage.py migrate --noinput
```

Then starts:
```
gunicorn workos_project.wsgi --bind 0.0.0.0:$PORT --workers 2 --timeout 120
```

Visit your Railway URL — you should see the WorkOS login page! 🎉

---

## Step 5 — Create your first account

Register at `/register/` — since this is your own deployment,
you're the admin. You can also create a superuser:

```bash
# In Railway → your service → Shell tab:
python manage.py createsuperuser
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `DisallowedHost` error | Add your Railway URL to `ALLOWED_HOSTS` env variable |
| Static files not loading | Make sure `whitenoise` is in requirements.txt |
| DB errors | Railway runs `migrate` automatically via Procfile `release:` command |
| 500 errors | Set `DEBUG=True` temporarily, check logs, then set back to `False` |

---

## Custom Domain (Optional)

Railway → Settings → Domains → Add custom domain
Then update `ALLOWED_HOSTS` to include your domain.

---

## Important Notes

- **SQLite** works fine on Railway (persistent disk)
- For **high traffic** later, switch to Railway's PostgreSQL plugin
- WorkOS auto-migrates the DB on every deploy via `Procfile`
- All security headers and brute-force protection work in production
