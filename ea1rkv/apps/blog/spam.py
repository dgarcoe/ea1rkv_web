"""Conservative local rules; no visitor data is sent to external services."""
import re
import unicodedata
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from .models import BlogComment


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def spam_reason(text):
    normalized = normalize(text)
    links = re.findall(r"(?:https?://|www\.)[^\s<>]+", normalized)
    if len(links) >= 5:
        return "Cinco o más enlaces en un comentario"
    promotions = ("buy backlinks", "buy followers", "guaranteed income",
                  "comprar seguidores", "comprar backlinks", "casino bonus",
                  "bono de casino", "купить ссылки")
    if links and any(phrase in normalized for phrase in promotions):
        return "Enlace acompañado de publicidad habitual de spam"
    # Only learn exact repeats from quarantined spam, never from ordinary comments.
    if len(normalized) >= 40:
        for previous in BlogComment.objects.filter(status="spam").order_by("-pk").values_list("text", flat=True)[:500]:
            if normalize(previous) == normalized:
                return "Repetición de un comentario marcado como spam"
    return ""


def purge_spam():
    return BlogComment.objects.filter(
        status="spam", spam_since__lt=timezone.now() - timedelta(days=30)
    ).delete()[0]


def maybe_purge_spam():
    # Lazy daily maintenance, triggered by blog activity or the moderation list.
    key = "blog-spam-cleanup-v1"
    if cache.add(key, True, timeout=86400):
        try:
            purge_spam()
        except Exception:
            cache.delete(key)
            raise
