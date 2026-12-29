"""Fixed values used across the app, kept in one place."""

from datetime import timedelta

# The cookie that carries the sign-in token (a JWT), and how long a sign-in lasts.
SESSION_COOKIE = "session"
SESSION_LIFETIME = timedelta(hours=8)
MIN_PASSWORD_LENGTH = 12

SIGN_IN_WINDOW_SECONDS = 15 * 60
MAX_FAILURES_PER_EMAIL = 5
# Looser than per email: behind the frontend's proxy, all users share one address.
MAX_FAILURES_PER_IP = 30

# Methods that never change data, so they need no Origin check.
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# Current status: older updates are ignored, and a verified update counts this many times.
STATUS_MAX_AGE = timedelta(hours=2)
VERIFIED_WEIGHT = 2.0
