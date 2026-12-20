from django.utils import timezone
from rest_framework import authentication, exceptions

from .models import KEY_PREFIX, AgentKey, hash_key


class AgentKeyAuthentication(authentication.BaseAuthentication):
    """`Authorization: Bearer jai_…` or `X-Agent-Key: jai_…`. Sets request.auth to the AgentKey."""

    def authenticate(self, request):
        raw = request.headers.get('X-Agent-Key', '')
        if not raw:
            header = request.headers.get('Authorization', '')
            if header.startswith('Bearer '):
                raw = header[7:].strip()
        if not raw:
            return None
        if not raw.startswith(KEY_PREFIX):
            raise exceptions.AuthenticationFailed('Not a JobAI agent key.')
        key = AgentKey.objects.select_related('user').filter(key_hash=hash_key(raw), revoked_at__isnull=True).first()
        if key is None or not key.user.is_active:
            raise exceptions.AuthenticationFailed('Invalid or revoked agent key.')
        AgentKey.objects.filter(pk=key.pk).update(last_used_at=timezone.now())
        return key.user, key

    def authenticate_header(self, request):
        return 'Bearer'
