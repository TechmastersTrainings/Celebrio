from decimal import Decimal

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.catalog.models import Occasion, Package
from apps.orders.models import Coupon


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
