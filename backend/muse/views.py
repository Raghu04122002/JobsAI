import hmac

from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from applications.models import Application

from .ingest import save_report
from .models import MuseBlockedItem, MuseEmailUpdate, MuseResumeExample, MuseRun, MuseSkillGap
from .serializers import (
    MuseApplicationSerializer, MuseBlockedItemSerializer, MuseEmailUpdateSerializer, MuseReportSerializer,
    MuseResumeExampleSerializer, MuseRunListSerializer, MuseSkillGapSerializer,
)


class MuseReportIngestView(APIView):
    """POST /api/muse/report/ — Muse sends its daily report here.

    Auth: header `X-Muse-Token: <MUSE_INGEST_TOKEN>`. The report is saved for the
    user whose email is MUSE_USER_EMAIL. No JWT needed.
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        expected = getattr(settings, 'MUSE_INGEST_TOKEN', '')
        email = getattr(settings, 'MUSE_USER_EMAIL', '')
        if not expected or not email:
            return Response({'detail': 'Muse ingest is not configured on the server.'},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        given = request.headers.get('X-Muse-Token', '')
        if not hmac.compare_digest(given.encode(), expected.encode()):
            return Response({'detail': 'Invalid Muse token.'}, status=status.HTTP_401_UNAUTHORIZED)

        user = get_user_model().objects.filter(email__iexact=email).first()
        if user is None:
            return Response({'detail': 'MUSE_USER_EMAIL does not match any JobAI account.'},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)

        serializer = MuseReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = save_report(user, serializer.validated_data)
        return Response(result, status=status.HTTP_200_OK)


class MuseHealthView(APIView):
    """GET /api/muse/health/ — cheap call Muse can make first to wake the Render service."""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({'ok': True})


class MuseRunListView(APIView):
    """GET /api/muse/runs/ — every run's headline numbers, newest first."""

    def get(self, request):
        runs = MuseRun.objects.filter(user=request.user)
        return Response(MuseRunListSerializer(runs, many=True).data)


class MuseRunDetailView(APIView):
    """GET /api/muse/runs/<YYYY-MM-DD or latest>/ — everything the dashboard shows for one run."""

    def get(self, request, run_date):
        runs = MuseRun.objects.filter(user=request.user)
        run = runs.first() if run_date == 'latest' else get_object_or_404(runs, run_date=run_date)
        if run is None:
            return Response({'run': None})

        user = request.user
        applications = Application.objects.filter(
            user=user, source=Application.Source.MUSE, applied_date=run.run_date,
        ).order_by('company')
        emails = MuseEmailUpdate.objects.filter(user=user, run=run)
        blocked_open = MuseBlockedItem.objects.filter(user=user, status=MuseBlockedItem.Status.OPEN)
        skill_gaps = MuseSkillGap.objects.filter(user=user)[:15]
        examples = run.resume_examples.all().only('id', 'company', 'role', 'filename')

        return Response({
            'run': MuseRunListSerializer(run).data,
            'skipped': run.skipped,
            'applications': MuseApplicationSerializer(applications, many=True).data,
            'email_updates': MuseEmailUpdateSerializer(emails, many=True).data,
            'blocked': MuseBlockedItemSerializer(blocked_open, many=True).data,
            'skill_gaps': MuseSkillGapSerializer(skill_gaps, many=True).data,
            'resume_examples': MuseResumeExampleSerializer(examples, many=True).data,
        })


class MuseBlockedItemView(APIView):
    """PATCH /api/muse/blocked/<id>/ {"status": "resolved"|"open"} — mark a blocked item done."""

    def patch(self, request, pk):
        item = get_object_or_404(MuseBlockedItem, pk=pk, user=request.user)
        new_status = request.data.get('status')
        if new_status not in MuseBlockedItem.Status.values:
            return Response({'status': ['Must be "open" or "resolved".']}, status=status.HTTP_400_BAD_REQUEST)
        item.status = new_status
        item.resolved_at = timezone.now() if new_status == MuseBlockedItem.Status.RESOLVED else None
        item.save(update_fields=['status', 'resolved_at'])
        return Response(MuseBlockedItemSerializer(item).data)


class MuseResumeExamplePdfView(APIView):
    """GET /api/muse/resume-examples/<id>/pdf/ — the tailored resume PDF."""

    def get(self, request, pk):
        example = get_object_or_404(MuseResumeExample, pk=pk, user=request.user)
        response = HttpResponse(bytes(example.pdf), content_type='application/pdf')
        safe_name = ''.join(c for c in example.filename if c.isalnum() or c in ' ._-') or 'resume.pdf'
        response['Content-Disposition'] = f'inline; filename="{safe_name}"'
        return response
