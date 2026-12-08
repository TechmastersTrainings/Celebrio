import hashlib
import json
from datetime import timedelta
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from .models import CentralActivityLog, WebsiteVisit

def log_activity(
    action: str,
    module: str,
    record_id: str,
    actor=None,
    actor_role: str = 'SYSTEM',
    previous_value: dict = None,
    new_value: dict = None,
    ip_address: str = None,
    user_agent: str = None,
    status: str = 'SUCCESS',
    remarks: str = None
) -> CentralActivityLog:
    """
    Central helper to record an immutable audit log entry.
    Ordinary users cannot update or delete this record.
    """
    if actor and hasattr(actor, 'role') and (not actor_role or actor_role == 'SYSTEM'):
        actor_role = actor.role

    return CentralActivityLog.objects.create(
        actor=actor if (actor and getattr(actor, 'is_authenticated', False)) else None,
        actor_role=actor_role or 'ANONYMOUS',
        action=action,
        module=module,
        record_id=str(record_id),
        previous_value=previous_value or {},
        new_value=new_value or {},
        ip_address=ip_address,
        user_agent=user_agent[:500] if user_agent else None,
        status=status,
        remarks=remarks,
        timestamp=timezone.now()
    )


def extract_client_ip(request) -> str | None:
    """Extract the client IP from proxy headers or REMOTE_ADDR."""
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip() or None
    return request.META.get('REMOTE_ADDR') or None


def record_website_visit(
    *,
    visitor_id: str = '',
    session_id: str = '',
    path: str = '/',
    referrer: str = '',
    user_agent: str = '',
    ip_address: str | None = None,
) -> tuple[WebsiteVisit | None, bool]:
    """Record a public website visit, deduplicating rapid identical hits within 30s."""
    clean_path = (path or '/').strip()[:255] or '/'
    clean_session = (session_id or '').strip()[:64]
    clean_visitor = (visitor_id or '').strip()[:64]

    if not clean_visitor:
        fingerprint_src = f"{ip_address or 'anon'}|{(user_agent or '')[:120]}"
        clean_visitor = f"anon_{hashlib.sha256(fingerprint_src.encode('utf-8')).hexdigest()[:24]}"

    cutoff = timezone.now() - timedelta(seconds=30)
    recent_filter = WebsiteVisit.objects.filter(
        visitor_id=clean_visitor,
        path=clean_path,
        visited_at__gte=cutoff,
    )
    if clean_session:
        recent_filter = recent_filter.filter(session_id=clean_session)

    existing = recent_filter.first()
    if existing:
        return existing, False

    visit = WebsiteVisit.objects.create(
        visitor_id=clean_visitor,
        session_id=clean_session,
        path=clean_path,
        referrer=(referrer or '').strip()[:500],
        user_agent=(user_agent or '').strip()[:500],
        ip_address=ip_address,
    )
    return visit, True


def get_visit_summary() -> dict:
    """Return aggregate website visitor and page-view counts."""
    now_local = timezone.localtime(timezone.now())
    today_start = now_local.replace(hour=0, minute=0, second=0, microsecond=0)

    total_visits = WebsiteVisit.objects.count()
    unique_visitors = WebsiteVisit.objects.values('visitor_id').distinct().count()
    today_qs = WebsiteVisit.objects.filter(visited_at__gte=today_start)
    today_visits = today_qs.count()
    today_visitors = today_qs.values('visitor_id').distinct().count()

    return {
        'unique_visitors': unique_visitors,
        'total_visits': total_visits,
        'today_visitors': today_visitors,
        'today_visits': today_visits,
    }


def get_visit_analytics(days: int = 7) -> dict:
    """Return summary, daily trend, top pages, and recent visits for Admin telemetry."""
    summary = get_visit_summary()
    since = timezone.localtime(timezone.now()) - timedelta(days=max(1, days) - 1)
    since_start = since.replace(hour=0, minute=0, second=0, microsecond=0)

    daily_rows = (
        WebsiteVisit.objects.filter(visited_at__gte=since_start)
        .annotate(day=TruncDate('visited_at'))
        .values('day')
        .annotate(
            visits=Count('id'),
            unique_visitors=Count('visitor_id', distinct=True),
        )
        .order_by('day')
    )
    daily_trend = [
        {
            'date': row['day'].isoformat() if row['day'] else '',
            'visits': row['visits'],
            'unique_visitors': row['unique_visitors'],
        }
        for row in daily_rows
    ]

    top_pages = list(
        WebsiteVisit.objects.values('path')
        .annotate(
            visits=Count('id'),
            unique_visitors=Count('visitor_id', distinct=True),
        )
        .order_by('-visits')[:10]
    )

    recent_visits = [
        {
            'id': v.id,
            'visitor_id': v.visitor_id,
            'path': v.path,
            'referrer': v.referrer,
            'visited_at': v.visited_at.isoformat(),
        }
        for v in WebsiteVisit.objects.all()[:50]
    ]

    return {
        'summary': summary,
        'daily_trend': daily_trend,
        'top_pages': top_pages,
        'recent_visits': recent_visits,
    }

