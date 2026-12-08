import os
import secrets
from django.core.management.base import BaseCommand
from apps.accounts.models import User, UserRole, ApprovalStatus, DeveloperProfile
from apps.catalog.models import Occasion, Package, Addon, Template


class Command(BaseCommand):
    help = 'Seeds initial catalog packages, occasions, add-ons, and env-configured staff accounts.'

    def _upsert_staff_user(
        self,
        email: str,
        password: str,
        full_name: str,
        role: str,
        is_superuser: bool,
        skills: list[str],
        max_active_tickets: int,
    ) -> None:
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'full_name': full_name,
                'role': role,
                'is_staff': True,
                'is_superuser': is_superuser,
                'is_active': True,
            },
        )
        if password:
            user.set_password(password)
        elif created:
            user.set_password(secrets.token_urlsafe(24))
        user.role = role
        user.is_staff = True
        user.is_superuser = is_superuser
        user.is_active = True
        user.save()

        profile, _ = DeveloperProfile.objects.get_or_create(
            user=user,
            defaults={
                'approval_status': ApprovalStatus.APPROVED_ACTIVE,
                'can_produce_video': True,
                'max_active_tickets': max_active_tickets,
                'skills': skills,
            },
        )
        profile.approval_status = ApprovalStatus.APPROVED_ACTIVE
        profile.can_produce_video = True
        profile.save()
        self.stdout.write(self.style.SUCCESS(f"Configured {role}: {email}"))

    def handle(self, *args, **options):
        self.stdout.write("Seeding TechMasters Digital Celebrations catalog and accounts...")

        admin_email = os.getenv('SEED_ADMIN_EMAIL', '').strip().lower()
        admin_pwd = os.getenv('SEED_ADMIN_PASSWORD', '').strip()
        lead_dev_email = os.getenv('SEED_LEAD_DEV_EMAIL', '').strip().lower()
        dev_email = os.getenv('SEED_DEV_EMAIL', '').strip().lower()
        dev_pwd = os.getenv('SEED_DEV_PASSWORD', '').strip()

        if admin_email:
            self._upsert_staff_user(
                email=admin_email,
                password=admin_pwd,
                full_name='TechMasters System Administrator',
                role=UserRole.SUPER_ADMIN,
                is_superuser=True,
                skills=['Administration', 'Supervision', 'UI/UX'],
                max_active_tickets=10,
            )
        else:
            self.stdout.write("Skipping admin seed: SEED_ADMIN_EMAIL is not set.")

        if lead_dev_email:
            self._upsert_staff_user(
                email=lead_dev_email,
                password=dev_pwd or admin_pwd,
                full_name='Lead Creative Artisan',
                role=UserRole.DEV_ACTIVE,
                is_superuser=False,
                skills=['UI/UX', 'Invitations', 'Motion Graphics', 'Typography'],
                max_active_tickets=10,
            )

        if dev_email:
            self._upsert_staff_user(
                email=dev_email,
                password=dev_pwd,
                full_name='TechMasters Creative Developer',
                role=UserRole.DEV_ACTIVE,
                is_superuser=False,
                skills=['Digital Design', 'Audio Mixing', '300 DPI Cards'],
                max_active_tickets=5,
            )

        # Official catalog (₹399 / ₹499 / ₹599 price points) — see apps/catalog/catalog_data.py
        from apps.catalog.catalog_data import apply_catalog
        apply_catalog(Occasion, Package, Template, Addon)
        self.stdout.write(self.style.SUCCESS("Applied official celebration catalog."))
        self.stdout.write(self.style.SUCCESS("Catalog and configured accounts seeded successfully!"))
