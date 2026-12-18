from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.MuseHealthView.as_view(), name='muse-health'),
    path('report/', views.MuseReportIngestView.as_view(), name='muse-report'),
    path('runs/', views.MuseRunListView.as_view(), name='muse-runs'),
    path('runs/<str:run_date>/', views.MuseRunDetailView.as_view(), name='muse-run-detail'),
    path('blocked/<int:pk>/', views.MuseBlockedItemView.as_view(), name='muse-blocked'),
    path('resume-examples/<int:pk>/pdf/', views.MuseResumeExamplePdfView.as_view(), name='muse-resume-pdf'),
]
