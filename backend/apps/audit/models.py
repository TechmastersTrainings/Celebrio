from django.db import models
from django.conf import settings
from django.utils import timezone

class CentralActivityLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='activity_logs'
    )
    actor_role = models.CharField(max_length=50, default='SYSTEM')
    action = models.CharField(max_length=100, db_index=True)
    module = models.CharField(max_length=50, db_index=True)
    record_id = models.CharField(max_length=100, db_index=True)
    previous_value = models.JSONField(default=dict, blank=True)
    new_value = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[('SUCCESS', 'SUCCESS'), ('FAILURE', 'FAILURE')],
        default='SUCCESS'
    )
    remarks = models.TextField(null=True, blank=True)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = 'central_activity_logs'
        ordering = ['-timestamp']

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {self.action} by {self.actor_role} on {self.module}:{self.record_id} ({self.status})"


class WebsiteVisit(models.Model):
    """Tracks public website visits to measure unique visitors and total traffic."""
    id = models.BigAutoField(primary_key=True)
    visitor_id = models.CharField(max_length=64, db_index=True)
    session_id = models.CharField(max_length=64, blank=True, default='', db_index=True)
    path = models.CharField(max_length=255, default='/', db_index=True)
    referrer = models.CharField(max_length=500, blank=True, default='')
    user_agent = models.TextField(blank=True, default='')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    visited_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = 'website_visits'
        ordering = ['-visited_at']
        indexes = [
            models.Index(fields=['visited_at', 'visitor_id']),
        ]

    def __str__(self):
        return f"{self.visitor_id[:12]} -> {self.path} @ {self.visited_at:%Y-%m-%d %H:%M}"

