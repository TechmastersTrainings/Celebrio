from rest_framework import status, views
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .services import extract_client_ip, get_visit_summary, record_website_visit


class WebsiteVisitTrackView(views.APIView):
    """Records a public website page visit and returns current visitor totals."""
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        visit, created = record_website_visit(
            visitor_id=str(data.get('visitor_id') or ''),
            session_id=str(data.get('session_id') or ''),
            path=str(data.get('path') or '/'),
            referrer=str(data.get('referrer') or request.META.get('HTTP_REFERER', '')),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            ip_address=extract_client_ip(request),
        )
        summary = get_visit_summary()
        return Response(
            {
                'success': True,
                'data': {
                    'recorded': created,
                    'visitor_id': visit.visitor_id if visit else '',
                    **summary,
                },
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class WebsiteVisitStatsView(views.APIView):
    """Returns summary website visitor and page-view counts."""
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'success': True, 'data': get_visit_summary()}, status=status.HTTP_200_OK)
