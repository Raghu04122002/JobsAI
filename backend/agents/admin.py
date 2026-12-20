from django.contrib import admin

from .models import AgentKey, AgentReport


@admin.register(AgentKey)
class AgentKeyAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'last_four', 'created_at', 'last_used_at', 'revoked_at')
    readonly_fields = ('key_hash', 'last_four')


admin.site.register(AgentReport)
