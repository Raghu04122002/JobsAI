from django.db.models import Count, Max, Sum
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import AgentKeyAuthentication
from .ingest import save_agent_report
from .models import AgentKey, AgentReport
from .serializers import AgentKeySerializer, AgentReportIn, AgentReportSerializer


class AgentReportIngestView(APIView):
    """POST /api/v1/agent-reports/ — any AI agent sends the applications it made.

    Auth: `Authorization: Bearer jai_…` (a key from the Agents page). No JWT needed.
    """
    authentication_classes = [AgentKeyAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = AgentReportIn(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = save_agent_report(request.user, request.auth, serializer.validated_data)
        return Response(result, status=status.HTTP_200_OK)


class AgentKeyViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin,
                      viewsets.GenericViewSet):
    """The signed-in user's agent keys. Create returns the raw key once; delete revokes it."""
    serializer_class = AgentKeySerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return (
            AgentKey.objects.filter(user=self.request.user, revoked_at__isnull=True)
            .annotate(
                report_count=Count('reports'),
                last_report_at=Max('reports__received_at'),
                applications_reported=Sum('reports__applications_created'),
            )
        )

    def create(self, request, *args, **kwargs):
        name = (request.data.get('name') or '').strip()[:120]
        if not name:
            return Response({'name': ['Give the agent a name.']}, status=status.HTTP_400_BAD_REQUEST)
        key, raw = AgentKey.create_for(request.user, name)
        data = AgentKeySerializer(self.get_queryset().get(pk=key.pk)).data
        data['key'] = raw  # shown once; only a hash is stored
        return Response(data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        instance.revoked_at = timezone.now()
        instance.save(update_fields=['revoked_at'])


class AgentReportListView(APIView):
    """GET /api/agent-reports/ — the last 50 reports from all agents."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = AgentReport.objects.filter(user=request.user)[:50]
        return Response(AgentReportSerializer(qs, many=True).data)
