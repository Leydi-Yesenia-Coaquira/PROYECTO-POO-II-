"""Pruebas de control de acceso por roles y de baja lógica de usuarios."""
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import authenticate, get_user_model

from sales.models import Sale

User = get_user_model()


class RoleAccessMatrixTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            username='admin-role', password='clave-segura-123', role='admin'
        )
        cls.manager = User.objects.create_user(
            username='manager-role', password='clave-segura-123', role='manager'
        )
        cls.cashier = User.objects.create_user(
            username='cashier-role', password='clave-segura-123', role='cashier'
        )

    def test_anonymous_is_redirected_to_login(self):
        response = self.client.get(reverse('product_list'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response['Location'])

    def test_cashier_can_use_pos_and_query_sales_and_customers(self):
        self.client.force_login(self.cashier)
        allowed_urls = [
            reverse('home'),
            reverse('pos'),
            reverse('sale_list'),
            reverse('customer_list'),
            reverse('product_search_api') + '?q=flor',
        ]
        for url in allowed_urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_cashier_cannot_access_management_modules(self):
        self.client.force_login(self.cashier)
        forbidden_urls = [
            reverse('product_list'),
            reverse('category_list'),
            reverse('brand_list'),
            reverse('supplier_list'),
            reverse('inventory_list'),
            reverse('purchase_list'),
            reverse('sales_report'),
            reverse('product_report'),
            reverse('customer_report'),
            reverse('profit_report'),
        ]
        for url in forbidden_urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_manager_can_access_operational_modules(self):
        self.client.force_login(self.manager)
        allowed_urls = [
            reverse('product_list'),
            reverse('category_list'),
            reverse('brand_list'),
            reverse('supplier_list'),
            reverse('inventory_list'),
            reverse('purchase_list'),
            reverse('sales_report'),
            reverse('product_report'),
            reverse('customer_report'),
            reverse('profit_report'),
        ]
        for url in allowed_urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_only_admin_manages_users_and_settings(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse('user_list')).status_code, 302)
        self.assertEqual(self.client.get(reverse('settings')).status_code, 302)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('user_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('settings')).status_code, 200)

    def test_cashier_cannot_cancel_or_confirm_sales(self):
        sale = Sale.objects.create(
            cashier=self.manager, status='pending', grand_total=100
        )
        self.client.force_login(self.cashier)

        cancel_response = self.client.post(reverse('sale_cancel', args=[sale.pk]))
        confirm_response = self.client.post(reverse('sale_confirm', args=[sale.pk]))

        self.assertEqual(cancel_response.status_code, 403)
        self.assertEqual(confirm_response.status_code, 403)

    def test_manager_can_cancel_sale(self):
        sale = Sale.objects.create(
            cashier=self.manager, status='completed', grand_total=100
        )
        self.client.force_login(self.manager)

        response = self.client.post(reverse('sale_cancel', args=[sale.pk]))

        self.assertEqual(response.status_code, 200)
        sale.refresh_from_db()
        self.assertEqual(sale.status, 'cancelled')


class DeactivatedStaffLoginTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='baja-logica',
            password='clave-segura-123',
            role='cashier',
            is_active_staff=False,
        )

    def test_deactivated_staff_cannot_authenticate(self):
        self.assertIsNone(
            authenticate(username='baja-logica', password='clave-segura-123')
        )

    def test_deactivated_staff_cannot_login(self):
        self.assertFalse(
            self.client.login(username='baja-logica', password='clave-segura-123')
        )

    def test_active_session_is_revoked_after_deactivation(self):
        active_user = User.objects.create_user(
            username='se-desactiva',
            password='clave-segura-123',
            role='cashier',
        )
        self.assertTrue(
            self.client.login(username='se-desactiva', password='clave-segura-123')
        )

        active_user.is_active_staff = False
        active_user.save(update_fields=['is_active_staff'])

        response = self.client.get(reverse('pos'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response['Location'])


class SaleManagementRoleTest(TestCase):
    def test_role_helpers(self):
        admin = User(role='admin')
        manager = User(role='manager')
        cashier = User(role='cashier')

        self.assertTrue(admin.has_sale_management_access())
        self.assertTrue(manager.has_sale_management_access())
        self.assertFalse(cashier.has_sale_management_access())


class LoginNextRedirectTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='login-next', password='clave-segura-123', role='cashier'
        )

    def test_redirige_a_url_interna(self):
        response = self.client.post(
            reverse('login') + '?next=/pos/',
            {'username': 'login-next', 'password': 'clave-segura-123'},
        )
        self.assertRedirects(response, '/pos/')

    def test_ignora_url_externa(self):
        response = self.client.post(
            reverse('login') + '?next=https://sitio-malicioso.example/',
            {'username': 'login-next', 'password': 'clave-segura-123'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('sitio-malicioso', response['Location'])
