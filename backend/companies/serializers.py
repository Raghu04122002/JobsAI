from rest_framework import serializers

from applications.models import Application

from .models import Company

DETAIL_FIELDS = ('website', 'careers_url', 'linkedin_url', 'logo_url', 'industry', 'size', 'headquarters',
                 'founded', 'description')


class CompanyListSerializer(serializers.ModelSerializer):
    application_count = serializers.IntegerField(read_only=True)
    last_applied = serializers.DateField(read_only=True)

    class Meta:
        model = Company
        fields = ('id', 'name', 'industry', 'headquarters', 'logo_url', 'website', 'application_count', 'last_applied')


class CompanyApplicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Application
        fields = ('id', 'role', 'status', 'applied_date', 'job_link', 'location', 'salary', 'role_type',
                  'match_score', 'source', 'agent_name', 'confirmation', 'notes', 'job_description')


class CompanyDetailSerializer(serializers.ModelSerializer):
    applications = CompanyApplicationSerializer(many=True, read_only=True)

    class Meta:
        model = Company
        fields = ('id', 'name', *DETAIL_FIELDS, 'created_at', 'updated_at', 'applications')
        read_only_fields = ('id', 'name', 'created_at', 'updated_at', 'applications')
