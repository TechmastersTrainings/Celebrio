"""Outbound email notifications for customer submissions.

Every notification is queued with ``transaction.on_commit`` so a slow or failing
mail server can never block, break, or roll back a customer request. The SMTP
connection details and recipient list are configured through environment
variables (see ``.env.example``).
"""

import logging
from decimal import Decimal
from functools import wraps
from urllib.parse import quote

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils.html import escape

logger = logging.getLogger(__name__)


def _as_list(value):
    if isinstance(value, str):
        return [item.strip() for item in value.split(',') if item.strip()]
    return [item for item in (value or []) if item]


def _notification_recipients():
    return _as_list(getattr(settings, 'NOTIFICATION_EMAIL_RECIPIENTS', []))


def _frontend_url():
    return (getattr(settings, 'FRONTEND_APP_URL', '') or '').rstrip('/')


def _money(value):
    try:
        return f"₹{Decimal(str(value)):,.2f}"
    except (TypeError, ValueError):
        return str(value)


def _format_time(value):
    return value.strftime('%I:%M %p').lstrip('0') if value else ''


def _build_bodies(heading, intro, fields, action_url=None, action_label=None, footer_note=None):
    """Return a (plain_text, html) pair for a notification email."""
    text_lines = [heading, '', intro, '']
    for label, value in fields:
        text_lines.append(f"{label}: {value}")
    if action_url and action_label:
        text_lines += ['', f"{action_label}: {action_url}"]
    if footer_note:
        text_lines += ['', footer_note]
    text_lines += ['', '— TechMasters Digital Celebrations (automated message)']
    text_body = '\n'.join(text_lines)

    rows = ''.join(
        '<tr>'
        f'<th align="left" style="padding:8px 14px 8px 0;color:#6b5b3e;font-weight:600;'
        f'white-space:nowrap;vertical-align:top;">{escape(str(label))}</th>'
        f'<td style="padding:8px 0;color:#1f2937;">{escape(str(value))}</td>'
        '</tr>'
        for label, value in fields
    )
    action_html = ''
    if action_url and action_label:
        safe_url = escape(action_url)
        action_html = (
            '<p style="margin:22px 0 0;">'
            f'<a href="{safe_url}" style="background:#9a6b1f;color:#ffffff;padding:11px 20px;'
            'border-radius:8px;text-decoration:none;font-weight:600;display:inline-block;">'
            f'{escape(action_label)}</a></p>'
        )
    footer_html = (
        f'<p style="margin:18px 0 0;color:#6b7280;font-size:13px;">{escape(footer_note)}</p>'
        if footer_note else ''
    )

    html_body = f"""<!DOCTYPE html>
<html>
  <body style="margin:0;padding:0;background:#f6f3ec;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;">
    <div style="max-width:640px;margin:28px auto;background:#ffffff;border:1px solid #e7dfcf;border-radius:14px;overflow:hidden;">
      <div style="background:#1f1a12;padding:22px 26px;">
        <div style="color:#e7c873;font-size:12px;letter-spacing:2px;text-transform:uppercase;">TechMasters</div>
        <div style="color:#ffffff;font-size:21px;font-weight:700;margin-top:4px;">{escape(heading)}</div>
      </div>
      <div style="padding:24px 26px;">
        <p style="margin:0 0 16px;color:#374151;font-size:15px;line-height:1.6;">{escape(intro)}</p>
        <table style="border-collapse:collapse;width:100%;font-size:14px;line-height:1.5;">{rows}</table>
        {action_html}
        {footer_html}
      </div>
      <div style="padding:16px 26px;background:#faf7f0;border-top:1px solid #eee6d6;color:#9ca3af;font-size:12px;">
        TechMasters Digital Celebrations · automated notification
      </div>
    </div>
  </body>
</html>"""
    return text_body, html_body


def send_notification(subject, text_body, html_body=None, recipients=None, reply_to=None):
    """Send one email. Returns True on success and never raises."""
    if not getattr(settings, 'NOTIFICATION_EMAIL_ENABLED', True):
        logger.info('Email notifications disabled; skipped "%s".', subject)
        return False

    to = _as_list(recipients) or _notification_recipients()
    if not to:
        logger.warning('No notification recipients configured; skipped "%s".', subject)
        return False

    try:
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', None),
            to=to,
            reply_to=[reply_to] if reply_to else None,
        )
        if html_body:
            email.attach_alternative(html_body, 'text/html')
        email.send(fail_silently=False)
        logger.info('Sent notification "%s" to %s.', subject, ', '.join(to))
        return True
    except Exception:  # noqa: BLE001 - notifications must never break requests
        logger.exception('Failed to send notification "%s".', subject)
        return False


def _queue(*args, **kwargs):
    """Send after the surrounding database transaction commits."""
    transaction.on_commit(lambda: send_notification(*args, **kwargs))


def _safe(func):
    """Preparation errors must never break the customer's submission."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception:  # noqa: BLE001 - notifications are best-effort
            logger.exception('Failed to prepare notification "%s".', func.__name__)
            return None

    return wrapper


def _event_lines(events):
    lines = []
    for event in events:
        venue = ', '.join(part for part in (event.venue_name, event.venue_city, event.venue_address) if part)
        when = f"{event.event_date} {_format_time(event.start_time)}".strip()
        lines.append(f"{event.event_title} · {when}" + (f" · {venue}" if venue else ''))
    return lines


@_safe
def notify_new_order(order):
    """Email the team (and optionally the customer) about a new invitation order."""
    events = list(order.events.all().order_by('event_date', 'start_time'))
    event_summary = '; '.join(_event_lines(events)) or 'No ceremony details provided yet'

    fields = [
        ('Order reference', order.order_reference),
        ('Customer', order.customer_name),
        ('Mobile', order.customer_mobile),
        ('Email', order.customer_email or 'Not provided'),
        ('Occasion', order.occasion.display_name),
        ('Package', order.package.name),
        ('Payable amount', _money(order.total_amount_inr)),
        ('Physical card', 'Yes' if order.has_physical_card else 'No'),
        ('Completeness', f"{order.completeness_score}%"),
        ('Ceremonies', event_summary),
    ]
    if order.special_instructions:
        fields.append(('Special instructions', order.special_instructions))

    tracking_url = (
        f"{_frontend_url()}/tracking?ref={quote(order.order_reference)}"
        if _frontend_url() else None
    )
    subject = f"[New Invitation Order] {order.order_reference} - {order.customer_name}"
    text_body, html_body = _build_bodies(
        heading='New invitation order received',
        intro=(
            f"A new invitation request has been submitted by {order.customer_name}. "
            'Please review the requirements and assign a designer.'
        ),
        fields=fields,
        action_url=tracking_url,
        action_label='Open order tracking',
        footer_note='Reply to this email to contact the customer.' if order.customer_email else None,
    )
    _queue(
        subject,
        text_body,
        html_body,
        _notification_recipients(),
        order.customer_email or getattr(settings, 'NOTIFICATION_EMAIL_REPLY_TO', None),
    )

    # Customer acknowledgement (only when they gave us an email address).
    if order.customer_email:
        customer_subject = f"We received your invitation request - {order.order_reference}"
        customer_text, customer_html = _build_bodies(
            heading='Your celebration is in our hands',
            intro=(
                f"Thank you, {order.customer_name}! We have received your {order.occasion.display_name} "
                f"invitation request. Our creative team will review it and contact you on {order.customer_mobile}."
            ),
            fields=[
                ('Order reference', order.order_reference),
                ('Package', order.package.name),
                ('Amount payable', _money(order.total_amount_inr)),
                ('Ceremonies', event_summary),
            ],
            action_url=tracking_url,
            action_label='Track your order',
            footer_note='You do not need to pay anything until you approve your design preview.',
        )
        _queue(
            customer_subject,
            customer_text,
            customer_html,
            [order.customer_email],
            getattr(settings, 'NOTIFICATION_EMAIL_REPLY_TO', None),
        )


@_safe
def notify_new_callback(callback):
    """Email the team about a new support callback request."""
    fields = [
        ('Customer', callback.customer_name),
        ('Mobile', callback.customer_mobile),
        ('Preferred time', callback.preferred_callback_time),
        ('Needs help with', callback.assistance_required),
    ]
    if callback.order_reference:
        fields.append(('Related order', callback.order_reference))

    subject = f"[New Callback Request] {callback.customer_name} - {callback.customer_mobile}"
    text_body, html_body = _build_bodies(
        heading='New callback request',
        intro='A customer has asked for a call back from the TechMasters team.',
        fields=fields,
        footer_note='Please call the customer at the number above.',
    )
    _queue(subject, text_body, html_body, _notification_recipients())


@_safe
def notify_invitation_published(order, publication):
    """Email the team when a live digital invitation URL is published."""
    live_url = (
        f"{_frontend_url()}/invite/{quote(publication.neutral_slug)}"
        if _frontend_url() else f"/invite/{publication.neutral_slug}"
    )
    fields = [
        ('Order reference', order.order_reference),
        ('Customer', order.customer_name),
        ('Occasion', order.occasion.display_name),
        ('Live slug', publication.neutral_slug),
        ('Live URL', live_url),
        ('Expires at', publication.expires_at.strftime('%Y-%m-%d %H:%M %Z') if publication.expires_at else 'N/A'),
    ]
    subject = f"[Invitation Published Live] {order.order_reference} - {order.customer_name}"
    text_body, html_body = _build_bodies(
        heading='New digital invitation published live',
        intro=f"A digital invitation for {order.customer_name} is now active and live.",
        fields=fields,
        action_url=live_url if live_url.startswith('http') else None,
        action_label='Open live invitation',
    )
    _queue(subject, text_body, html_body, _notification_recipients())


@_safe
def notify_revision_request(order, revision, is_billable=False):
    """Email the team when a customer asks for design changes."""
    fields = [
        ('Order reference', order.order_reference),
        ('Customer', order.customer_name),
        ('Mobile', order.customer_mobile),
        ('Revision round', revision.round_number),
        ('Billable', 'Yes' if is_billable else 'No (included)'),
        ('Feedback', revision.customer_feedback),
    ]
    tracking_url = (
        f"{_frontend_url()}/tracking?ref={quote(order.order_reference)}"
        if _frontend_url() else None
    )
    subject = f"[New Revision Request] {order.order_reference} - round #{revision.round_number}"
    text_body, html_body = _build_bodies(
        heading='Customer requested design changes',
        intro='A customer has submitted revision feedback on their invitation draft.',
        fields=fields,
        action_url=tracking_url,
        action_label='Open order tracking',
    )
    _queue(subject, text_body, html_body, _notification_recipients())


@_safe
def notify_invitation_published(order, publication):
    """Email the team when a live digital invitation URL is published."""
    live_url = (
        f"{_frontend_url()}/invite/{quote(publication.neutral_slug)}"
        if _frontend_url() else f"/invite/{publication.neutral_slug}"
    )
    fields = [
        ('Order reference', order.order_reference),
        ('Customer', order.customer_name),
        ('Occasion', order.occasion.display_name),
        ('Live slug', publication.neutral_slug),
        ('Live URL', live_url),
        ('Expires at', publication.expires_at.strftime('%Y-%m-%d %H:%M %Z') if publication.expires_at else 'N/A'),
    ]
    subject = f"[Invitation Published Live] {order.order_reference} - {order.customer_name}"
    text_body, html_body = _build_bodies(
        heading='New digital invitation published live',
        intro=f"A digital invitation for {order.customer_name} is now active and live.",
        fields=fields,
        action_url=live_url if live_url.startswith('http') else None,
        action_label='Open live invitation',
    )
    _queue(subject, text_body, html_body, _notification_recipients())
