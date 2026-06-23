"""
WorkOS Security Layer
- Brute-force login protection (rate limiting)
- Suspicious activity detection
- Security headers middleware
- Input sanitization helpers
"""
import hashlib, time, re, html
from django.core.cache import cache
from django.http import HttpResponseForbidden
from django.utils.deprecation import MiddlewareMixin


# ── Brute-force / Rate Limit ──────────────────────────────────────────────────
MAX_LOGIN_ATTEMPTS = 5      # max fails before lockout
LOCKOUT_SECONDS    = 900    # 15 minutes
ATTEMPT_WINDOW     = 300    # 5-minute rolling window

def _ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    return xff.split(',')[0].strip() if xff else request.META.get('REMOTE_ADDR', '0.0.0.0')

def record_failed_login(request):
    key = f"login_fail:{_ip(request)}"
    attempts = cache.get(key, [])
    now = time.time()
    attempts = [t for t in attempts if now - t < ATTEMPT_WINDOW]
    attempts.append(now)
    cache.set(key, attempts, LOCKOUT_SECONDS)
    return len(attempts)

def clear_failed_logins(request):
    cache.delete(f"login_fail:{_ip(request)}")

def is_locked_out(request):
    key = f"login_fail:{_ip(request)}"
    attempts = cache.get(key, [])
    now = time.time()
    recent = [t for t in attempts if now - t < ATTEMPT_WINDOW]
    return len(recent) >= MAX_LOGIN_ATTEMPTS

def remaining_lockout(request):
    key = f"login_fail:{_ip(request)}"
    attempts = cache.get(key, [])
    now = time.time()
    recent = [t for t in attempts if now - t < ATTEMPT_WINDOW]
    if not recent:
        return 0
    oldest = min(recent)
    remaining = int(ATTEMPT_WINDOW - (now - oldest))
    return max(0, remaining)


# ── Input Sanitisation ────────────────────────────────────────────────────────
def sanitize(value, max_len=500):
    """Strip dangerous HTML/script tags and trim length."""
    if not isinstance(value, str):
        return value
    value = html.escape(value.strip())
    # Remove any leftover script/event patterns
    value = re.sub(r'(?i)(javascript:|vbscript:|on\w+\s*=)', '', value)
    return value[:max_len]

def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email or ''))

def password_strength(pw):
    """Return (is_strong, message)."""
    if len(pw) < 8:
        return False, 'Password must be at least 8 characters.'
    if not re.search(r'[A-Z]', pw):
        return False, 'Add at least one uppercase letter.'
    if not re.search(r'[0-9]', pw):
        return False, 'Add at least one number.'
    return True, 'Strong password.'


# ── Security Headers Middleware ────────────────────────────────────────────────
class SecurityHeadersMiddleware(MiddlewareMixin):
    def process_response(self, request, response):
        # Prevent clickjacking
        response['X-Frame-Options'] = 'DENY'
        # Block MIME sniffing
        response['X-Content-Type-Options'] = 'nosniff'
        # XSS filter for old browsers
        response['X-XSS-Protection'] = '1; mode=block'
        # Referrer policy
        response['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        # Permissions policy — disable unneeded browser features
        response['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        # Content Security Policy — restrict external resources
        response['Content-Security-Policy'] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' cdn.jsdelivr.net; "
            "font-src 'self' cdn.jsdelivr.net; "
            "img-src 'self' data:; "
            "connect-src 'self';"
        )
        return response


# ── Login Activity Log ────────────────────────────────────────────────────────
def log_login(request, success=True):
    """Store last 5 login events in cache (no DB needed)."""
    key = f"activity:{request.user.id if request.user.is_authenticated else 'anon'}"
    log = cache.get(key, [])
    log.insert(0, {
        'ip': _ip(request),
        'ua': request.META.get('HTTP_USER_AGENT', '')[:80],
        'ts': time.strftime('%d %b %Y, %H:%M'),
        'ok': success
    })
    cache.set(key, log[:5], 86400 * 7)   # keep 7 days

def get_activity(user_id):
    return cache.get(f"activity:{user_id}", [])
