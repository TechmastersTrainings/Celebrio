from decimal import Decimal

from django.conf import settings
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import WebsiteVisit
from apps.catalog.models import Occasion, Package
from apps.orders.models import Coupon
from apps.tickets.models import TicketStatus


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    NOTIFICATION_EMAIL_ENABLED=True,
    NOTIFICATION_EMAIL_RECIPIENTS=['ops@example.com'],
    NOTIFICATION_EMAIL_REPLY_TO='support@example.com',
    DEFAULT_FROM_EMAIL='TechMasters <no-reply@example.com>',
    FRONTEND_APP_URL='https://celebrations.example.com',
)
class EmailNotificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.occasion = Occasion.objects.create(
            slug='wedding',
            display_name='Royal Wedding',
            description='Grand wedding celebrations',
            is_active=True,
        )
        self.package = Package.objects.create(
            occasion=self.occasion,
            name='Royal Heritage',
            code='ROYAL_HERITAGE',
            base_price_inr=Decimal('999.00'),
            is_active=True,
        )
        Coupon.objects.create(
            code='AUTO12',
            description='Default 12% Celebration Offer',
            discount_type='PERCENTAGE',
            discount_value=Decimal('12.00'),
            is_active=True,
            is_public=True,
            is_system_default_offer=True,
        )

    def _create_order(self):
        payload = {
            'customer_name': 'Rahul Deshmukh',
            'customer_mobile': '9916354338',
            'customer_email': 'rahul@example.com',
            'occasion_id': str(self.occasion.id),
            'package_id': str(self.package.id),
            'events': [
                {
                    'event_title': 'Muhurtham',
                    'event_date': '2026-12-18',
                    'start_time': '10:30',
                    'venue_name': 'Sri Krishna Palace',
                    'venue_address': 'Bidar, Karnataka',
                }
            ],
        }
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse('order_create'), payload, format='json')

    def test_new_order_emails_team_and_customer(self):
        response = self._create_order()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertEqual(len(mail.outbox), 2)
        team_mail, customer_mail = mail.outbox
        self.assertEqual(team_mail.to, ['ops@example.com'])
        self.assertIn('New Invitation Order', team_mail.subject)
        self.assertIn('9916354338', team_mail.body)
        self.assertIn('https://celebrations.example.com/tracking', team_mail.body)
        self.assertEqual(team_mail.reply_to, ['rahul@example.com'])

        self.assertEqual(customer_mail.to, ['rahul@example.com'])
        self.assertIn('We received your invitation request', customer_mail.subject)

    def test_new_callback_emails_team(self):
        payload = {
            'customer_name': 'Suresh Kumar',
            'customer_mobile': '9916354338',
            'preferred_callback_time': 'Evening 5 PM',
            'assistance_required': 'Need help filling wedding function details',
        }
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse('callback_create'), payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['ops@example.com'])
        self.assertIn('New Callback Request', mail.outbox[0].subject)
        self.assertIn('Need help filling wedding function details', mail.outbox[0].body)

    @override_settings(NOTIFICATION_EMAIL_ENABLED=False)
    def test_notifications_can_be_disabled(self):
        response = self._create_order()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        NOTIFICATION_EMAIL_ENABLED=True,
        NOTIFICATION_EMAIL_RECIPIENTS=['support@techmastersinnovations.in'],
    )
    def test_invitation_published_emails_support(self):
        create_res = self._create_order()
        order_ref = create_res.data['data']['order_reference']
        mail.outbox.clear()

        from apps.orders.models import Order
        order = Order.objects.get(order_reference=order_ref)
        order.ticket.status = TicketStatus.PAYMENT_DONE
        order.ticket.save(update_fields=['status'])

        admin = User.objects.create_user(
            email='admin@example.com',
            password='TestPassword123!',
            full_name='Admin User',
            role=UserRole.SUPER_ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_authenticate(user=admin)
        with self.captureOnCommitCallbacks(execute=True):
            pub_res = self.client.post(
                reverse('publishing_authorize'),
                {'order_reference': order_ref, 'custom_slug': 'rahul-royal-wedding'},
                format='json',
            )
        self.assertEqual(pub_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['support@techmastersinnovations.in'])
        self.assertIn('Invitation Published Live', mail.outbox[0].subject)


class SupportNotificationDefaultsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.occasion = Occasion.objects.create(
            slug='wedding-default-mail',
            display_name='Royal Wedding',
            description='Grand wedding celebrations',
            is_active=True,
        )
        self.package = Package.objects.create(
            occasion=self.occasion,
            name='Royal Heritage',
            code='ROYAL_HERITAGE_DEF',
            base_price_inr=Decimal('999.00'),
            is_active=True,
        )
        Coupon.objects.create(
            code='AUTO12',
            description='Default 12% Celebration Offer',
            discount_type='PERCENTAGE',
            discount_value=Decimal('12.00'),
            is_active=True,
            is_public=True,
            is_system_default_offer=True,
        )

    def test_support_email_is_configured_and_receives_new_invitation_email(self):
        self.assertIn('support@techmastersinnovations.in', settings.NOTIFICATION_EMAIL_RECIPIENTS)
        payload = {
            'customer_name': 'Aarav Rao',
            'customer_mobile': '9916354338',
            'occasion_id': str(self.occasion.id),
            'package_id': str(self.package.id),
        }
        with override_settings(
            EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
            NOTIFICATION_EMAIL_ENABLED=True,
        ):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(reverse('order_create'), payload, format='json')
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            self.assertTrue(any('support@techmastersinnovations.in' in msg.to for msg in mail.outbox))


class WebsiteVisitorAnalyticsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            email='admin@example.com',
            password='TestPassword123!',
            full_name='Admin User',
            role=UserRole.SUPER_ADMIN,
            is_staff=True,
            is_superuser=True,
        )

    def test_track_visits_counts_unique_visitors_and_deduplicates(self):
        track_url = reverse('website_visit_track')
        stats_url = reverse('website_visit_stats')

        # Visitor 1 hits home
        r1 = self.client.post(track_url, {'visitor_id': 'vis_one', 'session_id': 'ses_1', 'path': '/'}, format='json')
        self.assertEqual(r1.status_code, status.HTTP_201_CREATED)
        self.assertTrue(r1.data['data']['recorded'])

        # Duplicate hit by same visitor/session/path within 30s is deduplicated
        r1_dup = self.client.post(track_url, {'visitor_id': 'vis_one', 'session_id': 'ses_1', 'path': '/'}, format='json')
        self.assertEqual(r1_dup.status_code, status.HTTP_200_OK)
        self.assertFalse(r1_dup.data['data']['recorded'])

        # Visitor 1 visits /catalog -> total visits 2, unique visitors still 1
        r1_cat = self.client.post(track_url, {'visitor_id': 'vis_one', 'session_id': 'ses_1', 'path': '/catalog'}, format='json')
        self.assertEqual(r1_cat.status_code, status.HTTP_201_CREATED)

        # Visitor 2 visits / -> total visits 3, unique visitors 2
        r2 = self.client.post(track_url, {'visitor_id': 'vis_two', 'session_id': 'ses_2', 'path': '/'}, format='json')
        self.assertEqual(r2.status_code, status.HTTP_201_CREATED)

        stats_res = self.client.get(stats_url)
        self.assertEqual(stats_res.status_code, status.HTTP_200_OK)
        self.assertEqual(stats_res.data['data']['unique_visitors'], 2)
        self.assertEqual(stats_res.data['data']['total_visits'], 3)
        self.assertEqual(stats_res.data['data']['today_visitors'], 2)
        self.assertEqual(WebsiteVisit.objects.count(), 3)

        # Admin metrics and detailed analytics expose visitor counts
        self.client.force_authenticate(user=self.admin)
        metrics_res = self.client.get(reverse('admin_metrics'))
        self.assertEqual(metrics_res.status_code, status.HTTP_200_OK)
        self.assertEqual(metrics_res.data['data']['website_unique_visitors'], 2)
        self.assertEqual(metrics_res.data['data']['website_total_visits'], 3)

        visitors_res = self.client.get(reverse('admin_visitors'))
        self.assertEqual(visitors_res.status_code, status.HTTP_200_OK)
        self.assertEqual(visitors_res.data['data']['summary']['unique_visitors'], 2)
        self.assertEqual(len(visitors_res.data['data']['top_pages']), 2)
