from django.test import TestCase, Client
from django.contrib.auth import get_user_model

User = get_user_model()


class UserModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='testpass123',
            email='test@test.com', role='cashier'
        )
        self.admin = User.objects.create_superuser(
            username='testadmin', password='adminpass123',
            email='admin@test.com', role='admin'
        )

    def test_user_creation(self):
        self.assertEqual(self.user.username, 'testuser')
        self.assertEqual(self.user.role, 'cashier')
        self.assertTrue(self.user.check_password('testpass123'))

    def test_admin_creation(self):
        self.assertTrue(self.admin.is_superuser)
        self.assertTrue(self.admin.is_staff)
        self.assertEqual(self.admin.role, 'admin')

    def test_user_str(self):
        self.assertIn('testuser', str(self.user))

    def test_user_roles(self):
        self.assertEqual(self.user.role, 'cashier')
        self.admin.role = 'admin'
        self.assertEqual(self.admin.role, 'admin')

    def test_has_pos_access(self):
        self.assertTrue(self.user.has_pos_access())
        self.assertTrue(self.admin.has_pos_access())

    def test_has_reports_access(self):
        self.assertFalse(self.user.has_reports_access())
        self.assertTrue(self.admin.has_reports_access())

    def test_has_user_management_access(self):
        self.assertFalse(self.user.has_user_management_access())
        self.assertTrue(self.admin.has_user_management_access())


class LoginViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='loginuser', password='pass123', role='cashier'
        )

    def test_login_page_loads(self):
        response = self.client.get('/accounts/login/')
        self.assertEqual(response.status_code, 200)

    def test_login_success(self):
        response = self.client.post('/accounts/login/', {
            'username': 'loginuser',
            'password': 'pass123',
        })
        self.assertEqual(response.status_code, 302)

    def test_login_invalid(self):
        response = self.client.post('/accounts/login/', {
            'username': 'loginuser',
            'password': 'wrongpass',
        })
        self.assertEqual(response.status_code, 200)
