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
