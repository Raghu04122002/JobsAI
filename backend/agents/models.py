"""API keys that let any AI agent report applications to a user's JobAI account."""
import hashlib
import secrets

from django.db import models

KEY_PREFIX = 'jai_'


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class AgentKey(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='agent_keys')
    name = models.CharField(max_length=120, help_text='Shown as the source of this agent\'s applications')
    key_hash = models.CharField(max_length=64, unique=True)
    last_four = models.CharField(max_length=4)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} (…{self.last_four})'

    @classmethod
    def create_for(cls, user, name: str):
        """Create a key. Returns (AgentKey, raw_key). The raw key is never stored."""
        raw = KEY_PREFIX + secrets.token_urlsafe(32)
        key = cls.objects.create(user=user, name=name, key_hash=hash_key(raw), last_four=raw[-4:])
        return key, raw


class AgentReport(models.Model):
    """One report an agent sent. Kept so the dashboard can show 'last report' per agent."""
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='agent_reports')
    agent_key = models.ForeignKey(AgentKey, on_delete=models.SET_NULL, null=True, related_name='reports')
    agent_name = models.CharField(max_length=120)
    received_at = models.DateTimeField(auto_now_add=True)
    applications_created = models.PositiveIntegerField(default=0)
    applications_updated = models.PositiveIntegerField(default=0)
    companies_touched = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-received_at']
