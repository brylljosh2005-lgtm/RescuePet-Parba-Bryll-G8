from io import BytesIO, StringIO
import errno
import json
import tempfile
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
import base64

from .storage import SupabaseStorage

from .models import (
    AnimalCategory,
    AnimalReport,
    Barangay,
    CaseStatus,
    RescueCase,
    ReportPhoto,
    User,
)


class AccountFeatureTests(TestCase):
    def test_registration_assigns_community_role_and_hashes_password(self):
        response = self.client.post(reverse('register'), {
            'full_name': 'Test Member',
            'email': 'member@example.com',
            'contact_number': '09123456789',
            'password': 'StrongPass123!',
            'confirm_password': 'StrongPass123!',
        })
        self.assertRedirects(response, reverse('login'))
        user = User.objects.get(email='member@example.com')
        self.assertEqual(user.role, User.Role.COMMUNITY)
        self.assertTrue(user.check_password('StrongPass123!'))
        self.assertFalse(user.check_password('plain-text-password'))

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user('duplicate@example.com', 'Existing User', 'StrongPass123!')
        response = self.client.post(reverse('register'), {
            'full_name': 'Another User',
            'email': 'duplicate@example.com',
            'contact_number': '',
            'password': 'AnotherPass123!',
            'confirm_password': 'AnotherPass123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')

    def test_login_rejects_invalid_password_and_logout_ends_session(self):
        user = User.objects.create_user('member@example.com', 'Test Member', 'StrongPass123!')
        response = self.client.post(reverse('login'), {
            'email': user.email,
            'password': 'WrongPassword123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Incorrect email address or password')

        response = self.client.post(reverse('login'), {
            'email': user.email,
            'password': 'StrongPass123!',
        })
        self.assertRedirects(response, reverse('dashboard_redirect'), fetch_redirect_response=False)
        response = self.client.get(reverse('logout'))
        self.assertEqual(response.status_code, 405)
        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('home'))

    def test_role_dashboard_redirects_users_to_their_own_dashboard(self):
        community = User.objects.create_user('community@example.com', 'Community User', 'StrongPass123!')
        rescuer = User.objects.create_user('rescuer@example.com', 'Rescuer User', 'StrongPass123!', role=User.Role.RESCUER)

        self.client.force_login(community)
        self.assertRedirects(self.client.get(reverse('dashboard_redirect')), reverse('community_dashboard'))
        self.assertContains(self.client.get(reverse('community_dashboard')), 'Community Member')
        self.assertRedirects(self.client.get(reverse('rescuer_dashboard')), reverse('community_dashboard'))

        self.client.force_login(rescuer)
        self.assertRedirects(self.client.get(reverse('dashboard_redirect')), reverse('rescuer_dashboard'))
        self.assertContains(self.client.get(reverse('rescuer_dashboard')), 'Rescuer')
        self.assertRedirects(self.client.get(reverse('community_dashboard')), reverse('rescuer_dashboard'))

    def test_profile_update_is_limited_to_the_signed_in_user(self):
        user = User.objects.create_user('profile@example.com', 'Profile User', 'StrongPass123!')
        other = User.objects.create_user('other@example.com', 'Other User', 'StrongPass123!')
        self.client.force_login(user)

        response = self.client.post(reverse('profile'), {
            'full_name': 'Updated Name',
            'email': other.email,
            'contact_number': '09999999999',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')

        response = self.client.post(reverse('profile'), {
            'full_name': 'Updated Name',
            'email': 'profile@example.com',
            'contact_number': '09999999999',
        })
        self.assertRedirects(response, reverse('profile'))
        user.refresh_from_db()
        self.assertEqual(user.full_name, 'Updated Name')
        self.assertEqual(user.contact_number, '09999999999')


class AnimalReportFeatureTests(TestCase):
    png_bytes = base64.b64decode(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
    )

    def setUp(self):
        self.member = User.objects.create_user(
            'member@example.com',
            'Test Member',
            'StrongPass123!',
        )
        self.other = User.objects.create_user(
            'other@example.com',
            'Other Member',
            'StrongPass123!',
        )
        self.rescuer = User.objects.create_user(
            'rescuer@example.com',
            'Test Rescuer',
            'StrongPass123!',
            role=User.Role.RESCUER,
        )
        self.category = AnimalCategory.objects.create(name='Test Dog')
        self.barangay = Barangay.objects.create(name='Test Barangay')
        self.reported = CaseStatus.objects.get(name='Reported')
        CaseStatus.objects.get_or_create(
            name='Rescued',
            defaults={'sequence_no': 2},
        )

    def image(self, name='animal.png'):
        return SimpleUploadedFile(
            name,
            self.png_bytes,
            content_type='image/png',
        )

    def report_payload(self):
        return {
            'category': str(self.category.pk),
            'breed': 'Mixed breed',
            'animal_condition': 'Stray',
            'description': 'A friendly animal near the main road.',
            'barangay': str(self.barangay.pk),
            'location_detail': 'Near the public market',
        }

    def create_report(self):
        self.client.force_login(self.member)
        payload = self.report_payload()
        payload['photos'] = [self.image()]
        response = self.client.post(reverse('report_create'), payload)
        self.assertEqual(response.status_code, 302)
        return AnimalReport.objects.get(reporter=self.member)

    def test_create_requires_photo_and_creates_one_reported_case(self):
        self.client.force_login(self.member)
        response = self.client.post(
            reverse('report_create'),
            self.report_payload(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'At least one animal photo is required')
        self.assertFalse(AnimalReport.objects.exists())

        payload = self.report_payload()
        payload['photos'] = [self.image(), self.image('animal2.png')]
        response = self.client.post(reverse('report_create'), payload)
        self.assertEqual(response.status_code, 302)
        report = AnimalReport.objects.get(reporter=self.member)
        self.assertEqual(report.rescue_case.status.name, 'Reported')
        self.assertEqual(report.photos.count(), 2)
        self.assertEqual(RescueCase.objects.filter(report=report).count(), 1)

    @patch(
        'accounts.views.ReportPhoto.objects.create',
        side_effect=OSError('Supabase upload failed'),
    )
    def test_create_shows_storage_error_instead_of_server_error(self, mock_create):
        self.client.force_login(self.member)
        payload = self.report_payload()
        payload['photos'] = [self.image()]

        response = self.client.post(reverse('report_create'), payload)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'The photos could not be uploaded')
        self.assertFalse(AnimalReport.objects.exists())
        self.assertFalse(RescueCase.objects.exists())
        mock_create.assert_called_once()

    def test_report_cannot_have_more_than_five_photos(self):
        self.client.force_login(self.member)
        payload = self.report_payload()
        payload['photos'] = [self.image(f'animal{i}.png') for i in range(6)]
        response = self.client.post(reverse('report_create'), payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at most five animal photos')
        self.assertFalse(AnimalReport.objects.exists())

    def test_report_rejects_unknown_category_and_barangay_choices(self):
        self.client.force_login(self.member)
        for field in ('category', 'barangay'):
            payload = self.report_payload()
            payload[field] = '999999'
            payload['photos'] = [self.image(f'{field}.png')]
            response = self.client.post(reverse('report_create'), payload)
            self.assertEqual(response.status_code, 200)
            self.assertFalse(AnimalReport.objects.exists())

    def test_report_rejects_invalid_lengths_and_malformed_image_content(self):
        self.client.force_login(self.member)
        payload = self.report_payload()
        payload['description'] = 'Too short'
        payload['photos'] = [self.image()]
        response = self.client.post(reverse('report_create'), payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at least 10 characters')
        self.assertFalse(AnimalReport.objects.exists())

        payload = self.report_payload()
        payload['photos'] = [
            SimpleUploadedFile(
                'animal.png',
                b'not an image',
                content_type='image/png',
            ),
        ]
        response = self.client.post(reverse('report_create'), payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'not a valid JPEG, PNG, or WebP image')
        self.assertFalse(AnimalReport.objects.exists())

    def test_owner_can_edit_and_cancel_but_other_user_cannot(self):
        self.client.force_login(self.member)
        payload = self.report_payload()
        payload['photos'] = [self.image()]
        self.client.post(reverse('report_create'), payload)
        report = AnimalReport.objects.get(reporter=self.member)

        payload = self.report_payload()
        payload['breed'] = 'Updated breed'
        response = self.client.post(reverse('report_edit', args=[report.pk]), payload)
        self.assertEqual(response.status_code, 302)
        report.refresh_from_db()
        self.assertEqual(report.breed, 'Updated breed')

        self.client.force_login(self.other)
        response = self.client.post(
            reverse('report_edit', args=[report.pk]),
            payload,
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(AnimalReport.objects.filter(pk=report.pk).exists())

        self.client.force_login(self.member)
        response = self.client.get(reverse('report_cancel', args=[report.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'This will permanently delete the report')
        self.assertTrue(AnimalReport.objects.filter(pk=report.pk).exists())
        response = self.client.post(reverse('report_cancel', args=[report.pk]))
        self.assertRedirects(response, reverse('report_list'))
        self.assertFalse(AnimalReport.objects.filter(pk=report.pk).exists())

    def test_unauthenticated_user_is_redirected_from_report_list(self):
        response = self.client.get(reverse('report_list'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            f'{reverse("login")}?next={reverse("report_list")}',
        )

    def test_rescuer_cannot_create_community_animal_reports(self):
        self.client.force_login(self.rescuer)
        payload = self.report_payload()
        payload['photos'] = [self.image()]
        response = self.client.post(reverse('report_create'), payload)
        self.assertRedirects(response, reverse('rescuer_dashboard'))
        self.assertFalse(AnimalReport.objects.exists())

    def test_another_community_member_gets_404_for_report_detail(self):
        report = self.create_report()
        self.client.force_login(self.other)
        response = self.client.get(reverse('report_detail', args=[report.pk]))
        self.assertEqual(response.status_code, 404)

    def test_report_cancellation_changes_data_only_on_post(self):
        report = self.create_report()
        cancel_url = reverse('report_cancel', args=[report.pk])

        response = self.client.get(cancel_url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(AnimalReport.objects.filter(pk=report.pk).exists())

        response = self.client.put(cancel_url)
        self.assertEqual(response.status_code, 405)
        self.assertTrue(AnimalReport.objects.filter(pk=report.pk).exists())

        response = self.client.post(cancel_url)
        self.assertRedirects(response, reverse('report_list'))
        self.assertFalse(AnimalReport.objects.filter(pk=report.pk).exists())

    def test_owner_edit_persists_updated_report_details(self):
        report = self.create_report()
        payload = self.report_payload()
        payload['breed'] = 'Updated appearance'
        payload['description'] = 'Updated details for the reported animal.'
        payload['location_detail'] = 'Beside the town hall'

        response = self.client.post(
            reverse('report_edit', args=[report.pk]),
            payload,
        )
        self.assertRedirects(
            response,
            reverse('report_detail', args=[report.pk]),
            fetch_redirect_response=False,
        )
        report.refresh_from_db()
        self.assertEqual(report.breed, 'Updated appearance')
        self.assertEqual(report.description, payload['description'])
        self.assertEqual(report.location_detail, payload['location_detail'])

    def test_edit_and_cancel_are_blocked_after_status_change(self):
        self.client.force_login(self.member)
        payload = self.report_payload()
        payload['photos'] = [self.image()]
        self.client.post(reverse('report_create'), payload)
        report = AnimalReport.objects.get(reporter=self.member)
        report.rescue_case.status = CaseStatus.objects.get(name='Rescued')
        report.rescue_case.save()

        response = self.client.get(reverse('report_edit', args=[report.pk]))
        self.assertRedirects(
            response,
            reverse('report_detail', args=[report.pk]),
        )
        response = self.client.post(
            reverse('report_cancel', args=[report.pk]),
        )
        self.assertRedirects(
            response,
            reverse('report_detail', args=[report.pk]),
        )
        self.assertTrue(AnimalReport.objects.filter(pk=report.pk).exists())

    def test_logged_out_and_rescuer_cannot_access_report_routes(self):
        self.client.logout()
        response = self.client.get(reverse('report_list'))
        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.rescuer)
        response = self.client.get(reverse('report_list'))
        self.assertRedirects(response, reverse('rescuer_dashboard'))

    @override_settings(DEBUG=False)
    def test_missing_owned_report_returns_custom_not_found_page(self):
        self.client.force_login(self.member)
        response = self.client.get(reverse('report_detail', args=[999999]))
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        self.assertNotContains(response, 'Traceback', status_code=404)

    @override_settings(DEBUG=False)
    def test_unknown_url_returns_custom_404_page(self):
        response = self.client.get('/this-route-does-not-exist/')
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        self.assertNotContains(response, 'Traceback', status_code=404)


class SupabaseStorageTests(TestCase):
    @override_settings(
        SUPABASE_URL='',
        SUPABASE_SERVICE_ROLE_KEY='',
        SUPABASE_STORAGE_BUCKET='',
    )
    def test_requires_configuration(self):
        with self.assertRaises(ImproperlyConfigured):
            SupabaseStorage(supabase_url='', service_role_key='', bucket='')

    def test_url_and_path_validation(self):
        storage = SupabaseStorage(
            supabase_url='https://demo.supabase.co/',
            service_role_key='secret-key',
            bucket='animal-reports',
        )
        self.assertEqual(
            storage.url('animal_reports/2026/12/cat photo.png'),
            'https://demo.supabase.co/storage/v1/object/public/animal-reports/animal_reports/2026/12/cat%20photo.png',
        )
        with self.assertRaises(ValueError):
            storage.url('../etc/passwd')

    @patch('accounts.storage.urlopen')
    def test_save_exists_and_delete(self, mock_urlopen):
        storage = SupabaseStorage(
            supabase_url='https://demo.supabase.co',
            service_role_key='secret-key',
            bucket='animal-reports',
        )
        ok_resp = MagicMock()
        ok_resp.__enter__.return_value = ok_resp
        ok_resp.__exit__.return_value = False
        mock_urlopen.return_value = ok_resp

        saved_name = storage._save(
            'animal_reports/2026/12/pet.png',
            ContentFile(b'pngdata', name='pet.png'),
        )
        self.assertEqual(saved_name, 'animal_reports/2026/12/pet.png')
        self.assertTrue(storage.exists(saved_name))
        storage.delete(saved_name)

        mock_urlopen.side_effect = HTTPError(
            url='https://demo.supabase.co',
            code=404,
            msg='Not Found',
            hdrs=None,
            fp=BytesIO(b''),
        )
        self.assertFalse(storage.exists(saved_name))
        storage.delete(saved_name)

    @patch('accounts.storage.urlopen')
    def test_save_creates_public_bucket_when_missing(self, mock_urlopen):
        storage = SupabaseStorage(
            supabase_url='https://demo.supabase.co',
            service_role_key='secret-key',
            bucket='animal-reports',
        )
        missing_bucket = HTTPError(
            url='https://demo.supabase.co/storage/v1/object/animal-reports/pet.png',
            code=404,
            msg='Not Found',
            hdrs=None,
            fp=BytesIO(b'{"message":"Bucket not found"}'),
        )
        ok_resp = MagicMock()
        ok_resp.__enter__.return_value = ok_resp
        ok_resp.__exit__.return_value = False
        mock_urlopen.side_effect = [missing_bucket, ok_resp, ok_resp]

        saved_name = storage._save(
            'pet.png',
            ContentFile(b'pngdata', name='pet.png'),
        )

        self.assertEqual(saved_name, 'pet.png')
        self.assertEqual(mock_urlopen.call_count, 3)
        create_request = mock_urlopen.call_args_list[1].args[0]
        self.assertEqual(
            create_request.full_url,
            'https://demo.supabase.co/storage/v1/bucket',
        )
        self.assertEqual(
            json.loads(create_request.data),
            {'id': 'animal-reports', 'name': 'animal-reports', 'public': True},
        )
        self.assertEqual(create_request.get_header('Connection'), 'close')
        self.assertIn('context', mock_urlopen.call_args_list[1].kwargs)

    @patch('accounts.storage.time.sleep')
    @patch('accounts.storage.urlopen')
    def test_save_retries_transient_connection_reset(
        self,
        mock_urlopen,
        mock_sleep,
    ):
        storage = SupabaseStorage(
            supabase_url='https://demo.supabase.co',
            service_role_key='secret-key',
            bucket='animal-reports',
        )
        ok_resp = MagicMock()
        ok_resp.__enter__.return_value = ok_resp
        ok_resp.__exit__.return_value = False
        mock_urlopen.side_effect = [
            URLError(ConnectionResetError(errno.ECONNRESET, 'Connection reset')),
            ok_resp,
        ]

        saved_name = storage._save(
            'pet.png',
            ContentFile(b'pngdata', name='pet.png'),
        )

        self.assertEqual(saved_name, 'pet.png')
        self.assertEqual(mock_urlopen.call_count, 2)
        mock_sleep.assert_called_once_with(0.5)


class SeedDemoDataCommandTests(TestCase):
    def test_seed_demo_data_creates_roles_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                out = StringIO()
                call_command('seed_demo_data', stdout=out)
                call_command('seed_demo_data', stdout=out)

        self.assertTrue(
            User.objects.filter(email='member@rescuepet.local', role=User.Role.COMMUNITY).exists()
        )
        self.assertTrue(
            User.objects.filter(email='rescuer@rescuepet.local', role=User.Role.RESCUER).exists()
        )
        self.assertTrue(
            User.objects.filter(email='admin@rescuepet.local', is_superuser=True).exists()
        )
        member = User.objects.get(email='member@rescuepet.local')
        self.assertEqual(AnimalReport.objects.filter(reporter=member).count(), 3)
        self.assertEqual(ReportPhoto.objects.filter(report__reporter=member).count(), 3)
