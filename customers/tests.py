from django.test import TestCase
from customers.models import Customer


class CustomerModelTest(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(
            full_name='Kasun Silva',
            phone='+94 77 123 4567',
            email='kasun@gmail.com',
            address='123 Main Street, Colombo',
            city='Colombo'
        )

    def test_customer_creation(self):
        self.assertEqual(self.customer.full_name, 'Kasun Silva')
        self.assertEqual(self.customer.phone, '+94 77 123 4567')
        self.assertEqual(self.customer.email, 'kasun@gmail.com')

    def test_customer_str(self):
        self.assertEqual(str(self.customer), 'Kasun Silva')

    def test_customer_defaults(self):
        c = Customer.objects.create(full_name='Test Customer')
        self.assertEqual(c.phone, '')
        self.assertEqual(c.email, '')
        self.assertTrue(c.is_active)

    def test_customer_optional_fields(self):
        c = Customer.objects.create(full_name='Minimal', phone='+94 71 000 0000')
        self.assertEqual(c.email, '')
        self.assertEqual(c.address, '')
        self.assertEqual(c.city, '')
