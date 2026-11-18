from django.test import TestCase
from django.urls import reverse

from .models import User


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
        self.assertRedirects(response, reverse('dashboard_redirect'))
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
