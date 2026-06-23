# WorkOS – Freelancer Dashboard

A full-stack Django web application for solo freelancers.
100% free · No subscriptions · Fully responsive on all devices.

## 🚀 Quick Start

```bash
# 1. Install dependencies
pip install django djangorestframework requests

# 2. Run migrations
python manage.py migrate

# 3. (Optional) Load demo data
python manage.py shell -c "
from core.demo import seed
seed()
"

# 4. Start server
python manage.py runserver

# 5. Open http://127.0.0.1:8000
```

## 🔑 Demo Login
- **Email:** demo@workos.com  
- **Password:** demo1234

## 📱 Responsive Design
- ✅ Desktop (1200px+)
- ✅ Tablet (768px – 1024px)  
- ✅ Mobile (≤768px) — hamburger sidebar, touch-friendly
- ✅ Small mobile (≤480px) — single-column layouts

## 🔒 Security Features
- Brute-force lockout (5 attempts → 5-min lockout with countdown)
- CSRF protection on all forms
- HttpOnly session cookies
- Input sanitisation (XSS & injection prevention)
- User-scoped data isolation (no cross-user leaks)
- Security headers (CSP, X-Frame-Options, Referrer-Policy, etc.)
- Password strength validation (8 chars, uppercase, number)
- Login activity log (last 5 events with IP + device)

## ✨ Features
| Module       | Highlights |
|--------------|------------|
| Dashboard    | Stats, earnings chart, task checklist, AI alerts, Workpad strips |
| Clients      | Profiles, contact info, earnings history, notes |
| Projects     | Milestones, progress bar, budget vs logged hours |
| Tasks        | Priority levels, status toggle, filter tabs |
| Time         | Live stopwatch + manual log, weekly chart |
| Invoices     | CRUD, line items, tax, mark paid |
| Workpad      | Notes, plans, meetings, ideas, checklists with scheduling, pins, tags, colors |
| Settings     | Profile, password change, security overview, login activity, danger zone |
| Logout       | Beautiful animated confirmation page |

## 🗄️ Tech Stack
- **Backend:** Django 5 + Django REST Framework
- **Frontend:** Django Templates + Bootstrap 5.3
- **Database:** SQLite (auto-created)
- **Charts:** Chart.js
- **Icons:** Bootstrap Icons
