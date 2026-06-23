from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Sum, Count, Q
from django.views.decorators.http import require_http_methods
from django.core.exceptions import ValidationError
from datetime import date, timedelta
import json, re, html as html_module

from .models import *
from .security import (
    record_failed_login, clear_failed_logins, is_locked_out,
    remaining_lockout, sanitize, validate_email, password_strength,
    log_login, get_activity
)


# ── Helpers ───────────────────────────────────────────────────────────────────
def _ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    return xff.split(',')[0].strip() if xff else request.META.get('REMOTE_ADDR', '127.0.0.1')


def root_redirect(request):
    return redirect('dashboard' if request.user.is_authenticated else 'login')


# ── Auth ──────────────────────────────────────────────────────────────────────
def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    error = None
    locked = is_locked_out(request)
    minutes = remaining_lockout(request) // 60 + 1

    if request.method == 'POST':
        if locked:
            error = f'Too many failed attempts. Try again in {minutes} minute(s).'
        else:
            email    = sanitize(request.POST.get('email', ''), 254).lower()
            password = request.POST.get('password', '')
            if not email or not password:
                error = 'Both fields are required.'
            elif not validate_email(email):
                error = 'Enter a valid email address.'
            else:
                user = authenticate(request, username=email, password=password)
                if user:
                    clear_failed_logins(request)
                    login(request, user)
                    log_login(request, success=True)
                    return redirect('dashboard')
                else:
                    count = record_failed_login(request)
                    left  = max(0, 5 - count)
                    if left > 0:
                        error = f'Invalid email or password. {left} attempt(s) remaining.'
                    else:
                        error = f'Account temporarily locked. Try again in {minutes} minute(s).'
                        locked = True

    return render(request, 'core/login.html', {
        'error': error, 'locked': locked, 'minutes': minutes
    })


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    error = None
    if request.method == 'POST':
        name     = sanitize(request.POST.get('name', ''), 100).strip()
        email    = sanitize(request.POST.get('email', ''), 254).lower()
        password = request.POST.get('password', '')

        if not name or not email or not password:
            error = 'All fields are required.'
        elif not validate_email(email):
            error = 'Enter a valid email address.'
        elif User.objects.filter(username=email).exists():
            error = 'An account with this email already exists.'
        else:
            strong, msg = password_strength(password)
            if not strong:
                error = msg
            else:
                parts = name.split(' ', 1)
                user  = User.objects.create_user(
                    username=email, email=email, password=password,
                    first_name=parts[0],
                    last_name=parts[1] if len(parts) > 1 else '')
                UserProfile.objects.create(user=user)
                login(request, user)
                log_login(request, success=True)
                return redirect('dashboard')

    return render(request, 'core/register.html', {'error': error})


def logout_confirm(request):
    if not request.user.is_authenticated:
        return redirect('login')
    if request.method == 'POST':
        logout(request)
        return redirect('login')
    return render(request, 'core/logout_confirm.html', {'page': ''})


def logout_view(request):
    logout(request)
    return redirect('login')


# ── Dashboard ─────────────────────────────────────────────────────────────────
@login_required
def dashboard(request):
    user        = request.user
    today       = date.today()
    month_start = today.replace(day=1)
    week_start  = today - timedelta(days=6)

    monthly_earned  = Invoice.objects.filter(user=user, status='paid', paid_at__date__gte=month_start).aggregate(t=Sum('total'))['t'] or 0
    hours_week      = TimeEntry.objects.filter(user=user, date__gte=week_start).aggregate(t=Sum('hours'))['t'] or 0
    pending_total   = Invoice.objects.filter(user=user, status__in=['draft','sent','overdue']).aggregate(t=Sum('total'))['t'] or 0
    active_clients  = Client.objects.filter(user=user, status='active').count()
    pending_tasks   = Task.objects.filter(user=user, status__in=['pending','in_progress']).select_related('project','client')[:6]
    pending_invoices= Invoice.objects.filter(user=user, status__in=['draft','sent','overdue']).select_related('client')[:5]
    pinned_notes    = Workpad.objects.filter(user=user, is_pinned=True)[:3]
    todays_schedule = Workpad.objects.filter(user=user, scheduled_date=today, is_done=False).select_related('project')[:4]

    chart_data = []
    for i in range(5, -1, -1):
        d       = today - timedelta(days=30*i)
        m_start = d.replace(day=1)
        m_end   = m_start.replace(month=m_start.month % 12 + 1, day=1) if m_start.month < 12 else m_start.replace(year=m_start.year+1, month=1, day=1)
        amt     = Invoice.objects.filter(user=user, status='paid', paid_at__date__gte=m_start, paid_at__date__lt=m_end).aggregate(t=Sum('total'))['t'] or 0
        chart_data.append({'month': m_start.strftime('%b'), 'amount': float(amt)})

    alerts = []
    for p in Project.objects.filter(user=user, estimated_hours__gt=0):
        logged, estimated = float(p.logged_hours()), float(p.estimated_hours)
        if estimated > 0 and logged > estimated * 1.2:
            pct = int(((logged - estimated) / estimated) * 100)
            alerts.append({'type':'warning','title':'Scope creep','msg':f'{p.name} is {pct}% over estimate ({logged}h / {estimated}h)'})
    overdue = Invoice.objects.filter(user=user, status='overdue')
    if overdue.exists():
        ov_total = overdue.aggregate(t=Sum('total'))['t'] or 0
        alerts.append({'type':'danger','title':'Overdue invoices','msg':f'{overdue.count()} invoice(s) overdue — ₹{float(ov_total):,.0f} unpaid'})
    done_week = Task.objects.filter(user=user, status='done', created_at__date__gte=week_start).count()
    alerts.append({'type':'info','title':'Weekly summary','msg':f'{done_week} tasks completed · {float(hours_week):.1f}h logged this week'})

    return render(request, 'core/dashboard.html', {
        'monthly_earned': monthly_earned, 'hours_week': hours_week,
        'pending_total': pending_total, 'active_clients': active_clients,
        'pending_tasks': pending_tasks, 'pending_invoices': pending_invoices,
        'chart_data': json.dumps(chart_data), 'alerts': alerts,
        'pinned_notes': pinned_notes, 'todays_schedule': todays_schedule,
        'page': 'dashboard',
    })


# ── Clients ───────────────────────────────────────────────────────────────────
@login_required
def clients(request):
    qs          = Client.objects.filter(user=request.user)
    selected_id = request.GET.get('selected')
    selected    = get_object_or_404(Client, pk=selected_id, user=request.user) if selected_id else (qs.first() if qs.exists() else None)
    return render(request, 'core/clients.html', {'clients': qs, 'selected': selected, 'page': 'clients'})


@login_required
def client_add(request):
    if request.method == 'POST':
        c = Client.objects.create(
            user    = request.user,
            name    = sanitize(request.POST.get('name',''), 200),
            email   = sanitize(request.POST.get('email',''), 254),
            phone   = sanitize(request.POST.get('phone',''), 50),
            company = sanitize(request.POST.get('company',''), 200),
            status  = request.POST.get('status','active'),
            notes   = sanitize(request.POST.get('notes',''), 2000),
        )
        return redirect(f'/clients/?selected={c.pk}')
    return redirect('clients')


@login_required
def client_edit(request, pk):
    c = get_object_or_404(Client, pk=pk, user=request.user)
    if request.method == 'POST':
        c.name    = sanitize(request.POST.get('name',''), 200)
        c.email   = sanitize(request.POST.get('email',''), 254)
        c.phone   = sanitize(request.POST.get('phone',''), 50)
        c.company = sanitize(request.POST.get('company',''), 200)
        c.status  = request.POST.get('status', 'active')
        c.notes   = sanitize(request.POST.get('notes',''), 2000)
        c.save()
        return redirect(f'/clients/?selected={c.pk}')
    return redirect('clients')


@login_required
def client_delete(request, pk):
    get_object_or_404(Client, pk=pk, user=request.user).delete()
    return redirect('clients')


# ── Projects ──────────────────────────────────────────────────────────────────
@login_required
def projects(request):
    sf  = request.GET.get('status', 'all')
    qs  = Project.objects.filter(user=request.user).select_related('client').prefetch_related('milestones')
    if sf != 'all':
        qs = qs.filter(status=sf)
    return render(request, 'core/projects.html', {
        'projects': qs, 'clients': Client.objects.filter(user=request.user),
        'status_filter': sf, 'statuses': ['all','active','completed','paused','cancelled'],
        'page': 'projects',
    })


@login_required
def project_add(request):
    if request.method == 'POST':
        p = Project.objects.create(
            user   = request.user,
            client = get_object_or_404(Client, pk=request.POST.get('client_id','0'), user=request.user),
            name        = sanitize(request.POST.get('name',''), 200),
            description = sanitize(request.POST.get('description',''), 2000),
            status      = request.POST.get('status','active'),
            budget          = abs(float(request.POST.get('budget',0) or 0)),
            estimated_hours = abs(float(request.POST.get('estimated_hours',0) or 0)),
            due_date    = request.POST.get('due_date') or None,
        )
        for t in request.POST.getlist('milestone_title'):
            if t.strip():
                Milestone.objects.create(project=p, title=sanitize(t, 200))
        return redirect('projects')
    return redirect('projects')


@login_required
def project_edit(request, pk):
    p = get_object_or_404(Project, pk=pk, user=request.user)
    if request.method == 'POST':
        p.client        = get_object_or_404(Client, pk=request.POST.get('client_id','0'), user=request.user)
        p.name          = sanitize(request.POST.get('name',''), 200)
        p.description   = sanitize(request.POST.get('description',''), 2000)
        p.status        = request.POST.get('status','active')
        p.budget        = abs(float(request.POST.get('budget',0) or 0))
        p.estimated_hours = abs(float(request.POST.get('estimated_hours',0) or 0))
        p.due_date      = request.POST.get('due_date') or None
        p.save()
        p.milestones.all().delete()
        for t in request.POST.getlist('milestone_title'):
            if t.strip():
                Milestone.objects.create(project=p, title=sanitize(t, 200))
        return redirect('projects')
    return render(request, 'core/project_edit.html', {
        'project': p, 'clients': Client.objects.filter(user=request.user), 'page': 'projects'
    })


@login_required
def project_delete(request, pk):
    get_object_or_404(Project, pk=pk, user=request.user).delete()
    return redirect('projects')


@login_required
def milestone_toggle(request, pk, mid):
    m = get_object_or_404(Milestone, pk=mid, project__user=request.user)
    m.completed = not m.completed
    m.save()
    return JsonResponse({'completed': m.completed})


# ── Tasks ─────────────────────────────────────────────────────────────────────
@login_required
def tasks(request):
    sf  = request.GET.get('status','all')
    qs  = Task.objects.filter(user=request.user).select_related('project','client')
    if sf != 'all':
        qs = qs.filter(status=sf)
    return render(request, 'core/tasks.html', {
        'tasks': qs,
        'projects':     Project.objects.filter(user=request.user).select_related('client'),
        'clients':      Client.objects.filter(user=request.user),
        'status_filter': sf,
        'task_statuses': ['all','pending','in_progress','done'],
        'page': 'tasks',
    })


@login_required
def task_add(request):
    if request.method == 'POST':
        Task.objects.create(
            user        = request.user,
            title       = sanitize(request.POST.get('title',''), 300),
            description = sanitize(request.POST.get('description',''), 2000),
            project_id  = request.POST.get('project_id') or None,
            client_id   = request.POST.get('client_id') or None,
            status      = request.POST.get('status','pending'),
            priority    = request.POST.get('priority','medium'),
            due_date    = request.POST.get('due_date') or None,
        )
    return redirect(request.POST.get('next', 'tasks'))


@login_required
def task_toggle(request, pk):
    t = get_object_or_404(Task, pk=pk, user=request.user)
    t.status = 'done' if t.status != 'done' else 'pending'
    t.save()
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def task_delete(request, pk):
    get_object_or_404(Task, pk=pk, user=request.user).delete()
    return redirect(request.META.get('HTTP_REFERER', 'tasks'))


# ── Time ──────────────────────────────────────────────────────────────────────
@login_required
def time_tracking(request):
    entries     = TimeEntry.objects.filter(user=request.user).select_related('project','project__client')[:50]
    today       = date.today()
    week_start  = today - timedelta(days=6)
    week_stats  = []
    for i in range(6, -1, -1):
        d   = today - timedelta(days=i)
        hrs = TimeEntry.objects.filter(user=request.user, date=d).aggregate(t=Sum('hours'))['t'] or 0
        week_stats.append({'day': d.strftime('%a'), 'hours': float(hrs)})
    proj_stats  = TimeEntry.objects.filter(user=request.user).values('project__name','project__client__name').annotate(total=Sum('hours')).order_by('-total')[:6]
    total_hours = TimeEntry.objects.filter(user=request.user).aggregate(t=Sum('hours'))['t'] or 0
    week_hours  = TimeEntry.objects.filter(user=request.user, date__gte=week_start).aggregate(t=Sum('hours'))['t'] or 0
    return render(request, 'core/time.html', {
        'entries': entries,
        'projects': Project.objects.filter(user=request.user).select_related('client'),
        'week_stats': json.dumps(week_stats), 'proj_stats': proj_stats,
        'total_hours': total_hours, 'week_hours': week_hours, 'page': 'time',
    })


@login_required
def time_add(request):
    if request.method == 'POST':
        hours = float(request.POST.get('hours', 0) or 0)
        if 0 < hours <= 24:
            TimeEntry.objects.create(
                user        = request.user,
                project_id  = request.POST.get('project_id') or None,
                description = sanitize(request.POST.get('description',''), 300),
                hours       = hours,
                date        = request.POST.get('date') or date.today(),
            )
    return redirect('time')


@login_required
def time_delete(request, pk):
    get_object_or_404(TimeEntry, pk=pk, user=request.user).delete()
    return redirect('time')


# ── Invoices ──────────────────────────────────────────────────────────────────
@login_required
def invoices(request):
    sf  = request.GET.get('status','all')
    qs  = Invoice.objects.filter(user=request.user).select_related('client')
    if sf != 'all':
        qs = qs.filter(status=sf)
    stats = Invoice.objects.filter(user=request.user).aggregate(
        total_invoiced = Sum('total'),
        collected      = Sum('total', filter=Q(status='paid')),
        outstanding    = Sum('total', filter=Q(status__in=['draft','sent','overdue'])),
        overdue_amt    = Sum('total', filter=Q(status='overdue')),
    )
    return render(request, 'core/invoices.html', {
        'invoices': qs, 'stats': stats,
        'clients': Client.objects.filter(user=request.user),
        'status_filter': sf,
        'invoice_statuses': ['all','draft','sent','paid','overdue'],
        'page': 'invoices',
    })


@login_required
def invoice_detail(request, pk):
    inv = get_object_or_404(Invoice, pk=pk, user=request.user)
    return render(request, 'core/invoice_detail.html', {'invoice': inv, 'page': 'invoices'})


def _save_invoice_items(inv, request):
    descs = request.POST.getlist('item_description')
    qtys  = request.POST.getlist('item_quantity')
    rates = request.POST.getlist('item_rate')
    sub   = 0
    for i, desc in enumerate(descs):
        if desc.strip():
            qty = abs(float(qtys[i] if i < len(qtys) else 1))
            rate= abs(float(rates[i] if i < len(rates) else 0))
            amt = qty * rate
            sub += amt
            InvoiceItem.objects.create(
                invoice=inv, description=sanitize(desc, 300),
                quantity=qty, rate=rate, amount=amt)
    inv.subtotal   = sub
    inv.tax_amount = sub * float(inv.tax_rate) / 100
    inv.total      = inv.subtotal + inv.tax_amount
    inv.save()


@login_required
def invoice_add(request):
    if request.method == 'POST':
        client   = get_object_or_404(Client, pk=request.POST.get('client_id','0'), user=request.user)
        tax_rate = abs(float(request.POST.get('tax_rate', 0) or 0))
        inv = Invoice(
            user=request.user, client=client,
            status   = request.POST.get('status','draft'),
            due_date = request.POST.get('due_date') or None,
            tax_rate = tax_rate,
            notes    = sanitize(request.POST.get('notes',''), 1000),
        )
        inv.save()
        _save_invoice_items(inv, request)
        return redirect('invoices')
    return render(request, 'core/invoice_form.html', {
        'clients': Client.objects.filter(user=request.user), 'page': 'invoices'
    })


@login_required
def invoice_edit(request, pk):
    inv = get_object_or_404(Invoice, pk=pk, user=request.user)
    if request.method == 'POST':
        inv.client   = get_object_or_404(Client, pk=request.POST.get('client_id','0'), user=request.user)
        inv.status   = request.POST.get('status', inv.status)
        inv.due_date = request.POST.get('due_date') or None
        inv.tax_rate = abs(float(request.POST.get('tax_rate', 0) or 0))
        inv.notes    = sanitize(request.POST.get('notes',''), 1000)
        inv.items.all().delete()
        _save_invoice_items(inv, request)
        return redirect('invoices')
    return render(request, 'core/invoice_form.html', {
        'invoice': inv, 'clients': Client.objects.filter(user=request.user), 'page': 'invoices'
    })


@login_required
def invoice_delete(request, pk):
    get_object_or_404(Invoice, pk=pk, user=request.user).delete()
    return redirect('invoices')


@login_required
def invoice_mark_paid(request, pk):
    inv = get_object_or_404(Invoice, pk=pk, user=request.user)
    inv.status  = 'paid'
    inv.paid_at = timezone.now()
    inv.save()
    return redirect('invoices')


# ── Workpad ───────────────────────────────────────────────────────────────────
@login_required
def workpad(request):
    q          = sanitize(request.GET.get('q',''), 200)
    entry_type = request.GET.get('type','all')
    qs         = Workpad.objects.filter(user=request.user)
    if q:
        qs = qs.filter(Q(title__icontains=q)|Q(content__icontains=q)|Q(tags__icontains=q))
    if entry_type != 'all':
        qs = qs.filter(entry_type=entry_type)
    today = date.today()
    return render(request, 'core/workpad.html', {
        'entries':         qs,
        'q':               q,
        'entry_type':      entry_type,
        'scheduled_today': Workpad.objects.filter(user=request.user, scheduled_date=today, is_done=False),
        'upcoming':        Workpad.objects.filter(user=request.user, scheduled_date__gt=today, is_done=False).order_by('scheduled_date')[:5],
        'projects':        Project.objects.filter(user=request.user).select_related('client'),
        'clients':         Client.objects.filter(user=request.user),
        'type_choices':    Workpad.TYPE_CHOICES,
        'total_count':     Workpad.objects.filter(user=request.user).count(),
        'pinned_count':    Workpad.objects.filter(user=request.user, is_pinned=True).count(),
        'page':            'workpad',
    })


@login_required
def workpad_add(request):
    if request.method == 'POST':
        Workpad.objects.create(
            user           = request.user,
            title          = sanitize(request.POST.get('title',''), 300),
            content        = sanitize(request.POST.get('content',''), 10000),
            entry_type     = request.POST.get('entry_type','note'),
            priority       = request.POST.get('priority','medium'),
            tags           = sanitize(request.POST.get('tags',''), 300),
            project_id     = request.POST.get('project_id') or None,
            client_id      = request.POST.get('client_id') or None,
            scheduled_date = request.POST.get('scheduled_date') or None,
            color          = request.POST.get('color','green'),
            is_pinned      = request.POST.get('is_pinned') == 'on',
        )
    return redirect('workpad')


@login_required
def workpad_detail(request, pk):
    entry = get_object_or_404(Workpad, pk=pk, user=request.user)
    return render(request, 'core/workpad_detail.html', {'entry': entry, 'page': 'workpad'})


@login_required
def workpad_edit(request, pk):
    entry = get_object_or_404(Workpad, pk=pk, user=request.user)
    if request.method == 'POST':
        entry.title          = sanitize(request.POST.get('title',''), 300)
        entry.content        = sanitize(request.POST.get('content',''), 10000)
        entry.entry_type     = request.POST.get('entry_type','note')
        entry.priority       = request.POST.get('priority','medium')
        entry.tags           = sanitize(request.POST.get('tags',''), 300)
        entry.project_id     = request.POST.get('project_id') or None
        entry.client_id      = request.POST.get('client_id') or None
        entry.scheduled_date = request.POST.get('scheduled_date') or None
        entry.color          = request.POST.get('color','green')
        entry.is_pinned      = request.POST.get('is_pinned') == 'on'
        entry.save()
        return redirect('workpad_detail', pk=pk)
    return render(request, 'core/workpad_form.html', {
        'entry': entry,
        'projects':     Project.objects.filter(user=request.user).select_related('client'),
        'clients':      Client.objects.filter(user=request.user),
        'type_choices': Workpad.TYPE_CHOICES,
        'page':         'workpad',
    })


@login_required
def workpad_delete(request, pk):
    get_object_or_404(Workpad, pk=pk, user=request.user).delete()
    return redirect('workpad')


@login_required
def workpad_toggle_pin(request, pk):
    e = get_object_or_404(Workpad, pk=pk, user=request.user)
    e.is_pinned = not e.is_pinned
    e.save()
    return JsonResponse({'pinned': e.is_pinned})


@login_required
def workpad_toggle_done(request, pk):
    e = get_object_or_404(Workpad, pk=pk, user=request.user)
    e.is_done = not e.is_done
    e.save()
    return JsonResponse({'done': e.is_done})


# ── Settings & Profile ────────────────────────────────────────────────────────
@login_required
def settings_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    saved = False
    error = None
    if request.method == 'POST':
        name = sanitize(request.POST.get('name',''), 150).strip()
        if not name:
            error = 'Name cannot be empty.'
        else:
            parts = name.split(' ', 1)
            request.user.first_name = parts[0]
            request.user.last_name  = parts[1] if len(parts) > 1 else ''
            request.user.save()
            hr = abs(float(request.POST.get('hourly_rate', 0) or 0))
            profile.hourly_rate = hr
            profile.currency    = request.POST.get('currency', 'INR')
            profile.save()
            saved = True
    activity = get_activity(request.user.id)
    return render(request, 'core/settings.html', {
        'profile': profile, 'saved': saved, 'error': error,
        'active_tab': request.GET.get('tab','profile'),
        'activity': activity,
        'page': 'settings',
    })


@login_required
def change_password(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    pw_error   = None
    pw_success = False
    if request.method == 'POST':
        current = request.POST.get('current_password','')
        new_pw  = request.POST.get('new_password','')
        confirm = request.POST.get('confirm_password','')
        if not request.user.check_password(current):
            pw_error = 'Current password is incorrect.'
        elif new_pw != confirm:
            pw_error = 'New passwords do not match.'
        else:
            strong, msg = password_strength(new_pw)
            if not strong:
                pw_error = msg
            else:
                request.user.set_password(new_pw)
                request.user.save()
                update_session_auth_hash(request, request.user)
                pw_success = True
    activity = get_activity(request.user.id)
    return render(request, 'core/settings.html', {
        'profile': profile, 'saved': False,
        'pw_error': pw_error, 'pw_success': pw_success,
        'active_tab': 'security', 'activity': activity,
        'page': 'settings',
    })


# ── API ───────────────────────────────────────────────────────────────────────
@login_required
def api_task_toggle(request, pk):
    t = get_object_or_404(Task, pk=pk, user=request.user)
    t.status = 'done' if t.status != 'done' else 'pending'
    t.save()
    return JsonResponse({'status': t.status})
