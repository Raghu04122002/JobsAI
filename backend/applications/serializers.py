from rest_framework import serializers

from .models import Application


class ApplicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Application
        fields = (
            'id', 'user', 'company', 'role', 'status', 'applied_date', 'match_score', 'job_link', 'notes', 'created_at',
            'source', 'location', 'salary', 'role_type', 'confirmation',
            'company_id', 'job_description', 'agent_name', 'updates',
        )
        read_only_fields = ('id', 'user', 'created_at', 'source', 'company_id', 'agent_name')

    company_id = serializers.IntegerField(source='company_ref_id', read_only=True)
    updates = serializers.SerializerMethodField()

    def get_updates(self, obj):
        """Gmail updates Muse found for this application, newest first (interview invites, rejections…)."""
        emails = sorted(obj.muse_email_updates.all(), key=lambda e: (e.received_at or e.created_at), reverse=True)
        return [
            {'kind': e.kind, 'subject': e.subject, 'summary': e.summary,
             'received_at': e.received_at, 'deadline': e.deadline}
            for e in emails[:3]
        ]
