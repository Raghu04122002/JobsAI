from datetime import date, timedelta

from django.db.models import Count, Q
from rest_framework import permissions, viewsets, status
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.utils import timezone

from companies.services import attach_company
from core.permissions import IsOwner
from jobs.models import JobDescription

from .models import Application
from .serializers import ApplicationSerializer


def _parse_date(value):
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


class ApplicationPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'  # the dashboard asks for up to 1000 at once
    max_page_size = 1000


class ApplicationViewSet(viewsets.ModelViewSet):
    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]
    pagination_class = ApplicationPagination

    def get_queryset(self):
        """Filters: ?date=YYYY-MM-DD (one day), ?date_from= & ?date_to=, ?search= (company or role),
        ?source=MANUAL|MUSE|AGENT, ?status=APPLIED|…"""
        qs = Application.objects.filter(user=self.request.user).prefetch_related('muse_email_updates')
        if self.action != 'list':
            return qs
        p = self.request.query_params
        day = _parse_date(p.get('date'))
        if day:
            qs = qs.filter(applied_date=day)
        date_from, date_to = _parse_date(p.get('date_from')), _parse_date(p.get('date_to'))
        if date_from:
            qs = qs.filter(applied_date__gte=date_from)
        if date_to:
            qs = qs.filter(applied_date__lte=date_to)
        search = p.get('search', '').strip()
        if search:
            qs = qs.filter(Q(company__icontains=search) | Q(role__icontains=search))
        if p.get('source') in Application.Source.values:
            qs = qs.filter(source=p['source'])
        if p.get('status') in Application.Status.values:
            qs = qs.filter(status=p['status'])
        return qs

    def perform_create(self, serializer):
        app = serializer.save(user=self.request.user)
        attach_company(app)

    def perform_update(self, serializer):
        app = serializer.save()
        attach_company(app)

    @action(detail=False, methods=['get'], url_path='stats')
    def stats(self, request):
        """Totals across all applications (the list endpoint is paginated, so the
        dashboard can't count from page 1), plus per-day counts for one week."""
        qs = self.get_queryset()
        by_status = {s: 0 for s in Application.Status.values}
        for row in qs.values('status').annotate(n=Count('id')):
            by_status[row['status']] = row['n']

        try:
            week_start = date.fromisoformat(request.query_params.get('week_start', ''))
        except ValueError:
            today = timezone.localdate()
            week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)
        daily = [0] * 7
        week_rows = (
            qs.filter(applied_date__range=(week_start, week_end))
            .values('applied_date').annotate(n=Count('id'))
        )
        for row in week_rows:
            daily[(row['applied_date'] - week_start).days] = row['n']

        # Day-by-day counts for any range: ?date_from=&date_to= (default: last 30 days)
        range_to = _parse_date(request.query_params.get('date_to')) or timezone.localdate()
        range_from = _parse_date(request.query_params.get('date_from')) or range_to - timedelta(days=29)
        if (range_to - range_from).days > 366:
            range_from = range_to - timedelta(days=366)
        counts = {
            row['applied_date']: row['n']
            for row in qs.filter(applied_date__range=(range_from, range_to))
            .values('applied_date').annotate(n=Count('id'))
        }
        days = [
            {'date': (range_from + timedelta(days=i)).isoformat(), 'count': counts.get(range_from + timedelta(days=i), 0)}
            for i in range((range_to - range_from).days + 1)
        ]

        return Response({
            'total': qs.count(),
            'by_status': by_status,
            'week_start': week_start.isoformat(),
            'week_daily': daily,
            'days': days,
        })

    @action(detail=False, methods=['post'], url_path='from-job')
    def from_job(self, request):
        job_id = request.data.get('job_id')
        if not job_id:
            return Response({"error": "job_id is required"}, status=status.HTTP_400_BAD_REQUEST)
            
        job = get_object_or_404(JobDescription, id=job_id, user=request.user)
        
        app = Application.objects.create(
            user=request.user,
            company=job.company,
            role=job.role,
            status=Application.Status.APPLIED,
            applied_date=timezone.now().date(),
            job_link=job.apply_url[:500] if job.apply_url else '',
            location=job.location[:255],
            job_description=job.description,
        )
        attach_company(app)
        
        serializer = self.get_serializer(app)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
