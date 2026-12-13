"""
The contact form's second line of spam defence, behind the honeypot field and
the per-visitor rate limit.

Those two stop crude bots, but some still get through. In December 2026 the
form received short "I want to know your price" messages, each written in a
different language and well under the rate limit: a common automated spam run
whose bots load the page (so they carry a valid CSRF token) and leave the
honeypot empty.

These checks do not refuse a submission. A flagged message is still saved,
marked as spam in the admin with the reason, and sends no email alert. A real
visitor caught by a rule therefore loses nothing, and the visitor sees the same
success message either way, so a bot learns nothing from the response.
"""
import re
import time

from django.core import signing

# The form carries a signed note of when the page was rendered.
TOKEN_SALT = "portfolio.contact.started"
# A person cannot read the page and fill four fields in under this.
MIN_SECONDS = 3
# A token older than this is treated as replayed rather than as a slow writer.
MAX_AGE_SECONDS = 2 * 24 * 60 * 60

# The "your price" run: a short message asking for prices, and little else.
PRICE_PATTERN = re.compile(r"\bprices?\b", re.IGNORECASE)
SHORT_MESSAGE_CHARS = 200
# Real messages rarely carry more than a couple of links.
MAX_LINKS = 2
LINK_PATTERN = re.compile(r"https?://", re.IGNORECASE)


def new_token(now=None):
    """A signed timestamp to place in the rendered form."""
    return signing.dumps(int(now if now is not None else time.time()), salt=TOKEN_SALT)


def _timing_reason(token, now):
    if not token:
        return "Sent without loading the form."
    try:
        started = int(signing.loads(token, salt=TOKEN_SALT))
    except (signing.BadSignature, TypeError, ValueError):
        return "The form's timing field was altered."
    elapsed = now - started
    if elapsed < MIN_SECONDS:
        return f"Sent {max(elapsed, 0):.0f} seconds after the page loaded."
    if elapsed > MAX_AGE_SECONDS:
        return "Sent from a form loaded more than two days earlier."
    return ""


def _content_reason(subject, message):
    if len(message.strip()) <= SHORT_MESSAGE_CHARS and (
        PRICE_PATTERN.search(subject) or PRICE_PATTERN.search(message)
    ):
        return "Short message asking about prices, a known spam pattern."
    if len(LINK_PATTERN.findall(message)) > MAX_LINKS:
        return "Contains more than two links."
    return ""


def assess(cleaned_data, now=None):
    """
    The reason a valid submission looks like spam, or "" when it looks real.
    """
    now = now if now is not None else time.time()
    return _timing_reason(cleaned_data.get("started", ""), now) or _content_reason(
        cleaned_data.get("subject", ""), cleaned_data.get("message", "")
    )
