from rest_framework import serializers

from agents.serializers import CompanyDetailsIn
from applications.models import Application

from .models import MuseBlockedItem, MuseEmailUpdate, MuseResumeExample, MuseRun, MuseSkillGap


# ---------- Incoming report (what Muse POSTs) ----------

class _Summary(serializers.Serializer):
    applied_today = serializers.IntegerField(min_value=0, default=0)
    total_submitted = serializers.IntegerField(min_value=0, default=0)
    total_rejected = serializers.IntegerField(min_value=0, default=0)
    open_assessments = serializers.IntegerField(min_value=0, default=0)


class _AppIn(serializers.Serializer):
    company = serializers.CharField(max_length=255)
    role = serializers.CharField(max_length=255)
    location = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    salary = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    role_type = serializers.CharField(max_length=80, required=False, allow_blank=True, default='')
    job_url = serializers.URLField(max_length=500, required=False, allow_blank=True, default='')
    confirmation = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    match_score = serializers.IntegerField(min_value=0, max_value=100, required=False, default=0)
    applied_date = serializers.DateField(required=False, allow_null=True, default=None)
    job_description = serializers.CharField(max_length=50000, required=False, allow_blank=True, default='')
    company_details = CompanyDetailsIn(required=False, default=dict)


class _EmailIn(serializers.Serializer):
    message_id = serializers.CharField(max_length=255)
    type = serializers.ChoiceField(choices=MuseEmailUpdate.Kind.values)
    company = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    role = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    job_url = serializers.URLField(max_length=500, required=False, allow_blank=True, default='')
    subject = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    summary = serializers.CharField(required=False, allow_blank=True, default='')
    deadline = serializers.DateTimeField(required=False, allow_null=True, default=None)
    received_at = serializers.DateTimeField(required=False, allow_null=True, default=None)


class _BlockedIn(serializers.Serializer):
    company = serializers.CharField(max_length=255)
    role = serializers.CharField(max_length=255)
    job_url = serializers.URLField(max_length=500, required=False, allow_blank=True, default='')
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    action_needed = serializers.CharField(required=False, allow_blank=True, default='')
    status = serializers.ChoiceField(choices=MuseBlockedItem.Status.values, required=False, default='open')


class _SkippedIn(serializers.Serializer):
    reason = serializers.CharField(max_length=255)
    count = serializers.IntegerField(min_value=0, default=0)
    examples = serializers.ListField(child=serializers.CharField(max_length=300), required=False, default=list, max_length=20)


class _SkillGapIn(serializers.Serializer):
    skill = serializers.CharField(max_length=120)
    mentions = serializers.IntegerField(min_value=0, default=0)
    suggestion = serializers.CharField(required=False, allow_blank=True, default='')


class _ResumeExampleIn(serializers.Serializer):
    company = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    role = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    filename = serializers.CharField(max_length=255)
    pdf_base64 = serializers.CharField()


class MuseReportSerializer(serializers.Serializer):
    run_date = serializers.DateField()
    summary = _Summary()
    applications = _AppIn(many=True, required=False, default=list)
    email_updates = _EmailIn(many=True, required=False, default=list)
    blocked = _BlockedIn(many=True, required=False, default=list)
    skipped = _SkippedIn(many=True, required=False, default=list)
    skill_gaps = _SkillGapIn(many=True, required=False, default=list)
    resume_examples = _ResumeExampleIn(many=True, required=False, default=list)

    def validate_resume_examples(self, value):
        if len(value) > 5:
            raise serializers.ValidationError('Send at most 5 resume examples per run.')
        return value


# ---------- Outgoing (what the dashboard reads) ----------

class MuseRunListSerializer(serializers.ModelSerializer):
    class Meta:
        model = MuseRun
        fields = ('run_date', 'applied_today', 'total_submitted', 'total_rejected', 'open_assessments', 'received_at')


class MuseApplicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Application
        fields = ('id', 'company', 'role', 'location', 'salary', 'role_type', 'job_link', 'confirmation', 'status', 'applied_date')


class MuseEmailUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MuseEmailUpdate
        fields = ('id', 'kind', 'company', 'role', 'subject', 'summary', 'deadline', 'received_at')


class MuseBlockedItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = MuseBlockedItem
        fields = ('id', 'company', 'role', 'job_link', 'reason', 'action_needed', 'status', 'attempts', 'first_seen', 'last_seen')
        read_only_fields = ('id', 'company', 'role', 'job_link', 'reason', 'action_needed', 'attempts', 'first_seen', 'last_seen')


class MuseSkillGapSerializer(serializers.ModelSerializer):
    class Meta:
        model = MuseSkillGap
        fields = ('skill', 'mentions', 'suggestion', 'last_seen')


class MuseResumeExampleSerializer(serializers.ModelSerializer):
    class Meta:
        model = MuseResumeExample
        fields = ('id', 'company', 'role', 'filename')
