from django.db.models import Count, Max, Prefetch, Q
from rest_framework import mixins, permissions, viewsets

from applications.models import Application

from .models import Company
from .serializers import CompanyDetailSerializer, CompanyListSerializer


class CompanyViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                     viewsets.GenericViewSet):
    """GET /api/companies/?search=acme — companies you've applied to.
    GET /api/companies/<id>/ — details plus every application there, with job descriptions.
    PATCH /api/companies/<id>/ — edit the details by hand.
    """
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'patch', 'head', 'options']

    def get_queryset(self):
        qs = Company.objects.filter(user=self.request.user)
        if self.action == 'list':
            search = self.request.query_params.get('search', '').strip()
            if search:
                qs = qs.filter(Q(name__icontains=search) | Q(industry__icontains=search))
            return qs.annotate(
                application_count=Count('applications'), last_applied=Max('applications__applied_date'),
            ).order_by('-last_applied', 'name')
        return qs.prefetch_related(
            Prefetch('applications', queryset=Application.objects.order_by('-applied_date', '-created_at'))
        )

    def get_serializer_class(self):
        return CompanyListSerializer if self.action == 'list' else CompanyDetailSerializer
