from django.urls import path
from .views import WebsiteVisitTrackView, WebsiteVisitStatsView

urlpatterns = [
    path('visits/track/', WebsiteVisitTrackView.as_view(), name='website_visit_track'),
    path('visits/stats/', WebsiteVisitStatsView.as_view(), name='website_visit_stats'),
]
