from rest_framework import serializers

from applications.models import Application

from .models import AgentKey, AgentReport


# ---------- Incoming report (what an agent POSTs) ----------

class CompanyDetailsIn(serializers.Serializer):
    website = serializers.URLField(max_length=500, required=False, allow_blank=True)
    careers_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    linkedin_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    logo_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    industry = serializers.CharField(max_length=120, required=False, allow_blank=True)
    size = serializers.CharField(max_length=80, required=False, allow_blank=True)
    headquarters = serializers.CharField(max_length=255, required=False, allow_blank=True)
    founded = serializers.CharField(max_length=20, required=False, allow_blank=True)
    description = serializers.CharField(max_length=5000, required=False, allow_blank=True)


STATUS_IN = {
    'applied': Application.Status.APPLIED,
    'assessment': Application.Status.ASSESSMENT,
    'interview': Application.Status.INTERVIEW,
    'rejected': Application.Status.REJECTED,
    'offer': Application.Status.OFFER,
}


class ApplicationIn(serializers.Serializer):
    company = serializers.CharField(max_length=255)
    role = serializers.CharField(max_length=255)
    status = serializers.ChoiceField(choices=list(STATUS_IN), required=False, default='applied')
    applied_date = serializers.DateField(required=False, allow_null=True, default=None)
    job_url = serializers.URLField(max_length=500, required=False, allow_blank=True, default='')
    location = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    salary = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    role_type = serializers.CharField(max_length=80, required=False, allow_blank=True, default='')
    match_score = serializers.IntegerField(min_value=0, max_value=100, required=False, default=0)
    confirmation = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    notes = serializers.CharField(max_length=5000, required=False, allow_blank=True, default='')
    job_description = serializers.CharField(max_length=50000, required=False, allow_blank=True, default='')
    company_details = CompanyDetailsIn(required=False, default=dict)


class AgentReportIn(serializers.Serializer):
    agent = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    applications = ApplicationIn(many=True, max_length=200)


# ---------- Keys and reports (shown to the signed-in user) ----------

class AgentKeySerializer(serializers.ModelSerializer):
    reports = serializers.IntegerField(source='report_count', read_only=True)
    last_report_at = serializers.DateTimeField(read_only=True)
    applications_reported = serializers.IntegerField(read_only=True)

    class Meta:
        model = AgentKey
        fields = ('id', 'name', 'last_four', 'created_at', 'last_used_at', 'revoked_at',
                  'reports', 'last_report_at', 'applications_reported')
        read_only_fields = ('id', 'last_four', 'created_at', 'last_used_at', 'revoked_at')


class AgentReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentReport
        fields = ('id', 'agent_name', 'received_at', 'applications_created', 'applications_updated', 'companies_touched')
