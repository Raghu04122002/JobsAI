from rest_framework import serializers

from .models import Application


class ApplicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Application
        fields = (
            'id', 'user', 'company', 'role', 'status', 'applied_date', 'match_score', 'job_link', 'notes', 'created_at',
            'source', 'location', 'salary', 'role_type', 'confirmation',
            'company_id', 'job_description', 'agent_name',
        )
        read_only_fields = ('id', 'user', 'created_at', 'source', 'company_id', 'agent_name')

    company_id = serializers.IntegerField(source='company_ref_id', read_only=True)
