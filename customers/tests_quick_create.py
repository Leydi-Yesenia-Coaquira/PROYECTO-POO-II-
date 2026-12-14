"""Pruebas del alta rápida de clientes desde el POS."""
import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import AuditLog
from customers.models import Customer

User = get_user_model()


class QuickCustomerCreateTest(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(
            username='cajero', password='pass123', role='cashier'
        )
        self.client.force_login(self.usuario)
        self.url = reverse('customer_quick_create')

    def _post(self, payload):
        return self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type='application/json',
        )

    def test_crea_cliente_con_dni(self):
        respuesta = self._post({
            'full_name': 'Rosa Quispe',
            'document_type': 'DNI',
            'document_number': '12345678',
            'phone': '987654321',
            'email': 'rosa@example.com',
        })

        self.assertEqual(respuesta.status_code, 201)
        cuerpo = respuesta.json()
        self.assertTrue(cuerpo['created'])
        self.assertEqual(cuerpo['customer']['full_name'], 'Rosa Quispe')

        cliente = Customer.objects.get(pk=cuerpo['customer']['id'])
        self.assertEqual(cliente.customer_type, 'natural')
        self.assertTrue(cliente.is_active)
        self.assertTrue(AuditLog.objects.filter(
            action='CREATE_CUSTOMER',
            entity_type='Customer',
            entity_id=str(cliente.pk),
        ).exists())

    def test_ruc_crea_persona_juridica(self):
        respuesta = self._post({
            'full_name': 'Florería Bella Flor SAC',
            'document_type': 'RUC',
            'document_number': '20123456789',
        })

        self.assertEqual(respuesta.status_code, 201)
        cliente = Customer.objects.get(pk=respuesta.json()['customer']['id'])
        self.assertEqual(cliente.customer_type, 'juridica')

    def test_reutiliza_cliente_con_el_mismo_documento(self):
        existente = Customer.objects.create(
            full_name='Rosa Quispe',
            document_type='DNI',
            document_number='12345678',
        )

        respuesta = self._post({
            'full_name': 'Rosa Quispe de nuevo',
            'document_type': 'DNI',
            'document_number': '12345678',
        })

        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertFalse(cuerpo['created'])
        self.assertEqual(cuerpo['customer']['id'], existente.pk)
        self.assertEqual(
            Customer.objects.filter(document_number='12345678').count(), 1
        )

    def test_no_duplica_ni_reactiva_cliente_inactivo(self):
        inactivo = Customer.objects.create(
            full_name='Cliente antiguo',
            document_type='DNI',
            document_number='87654321',
            is_active=False,
        )

        respuesta = self._post({
            'full_name': 'Cliente antiguo',
            'document_type': 'DNI',
            'document_number': '87654321',
        })

        self.assertEqual(respuesta.status_code, 409)
        self.assertIn('desactivado', respuesta.json()['error'])
        self.assertEqual(
            Customer.objects.filter(document_number='87654321').count(), 1
        )
        inactivo.refresh_from_db()
        self.assertFalse(inactivo.is_active)

    def test_dni_invalido_no_crea_cliente(self):
        respuesta = self._post({
            'full_name': 'Rosa Quispe',
            'document_type': 'DNI',
            'document_number': '123',
        })

        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('documento', respuesta.json()['error'].lower())
        self.assertEqual(Customer.objects.count(), 0)

    def test_nombre_obligatorio(self):
        respuesta = self._post({
            'full_name': '   ',
            'document_type': 'NONE',
        })

        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('Nombre', respuesta.json()['error'])

    def test_metodo_get_no_permitido(self):
        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 405)

    def test_requiere_sesion(self):
        self.client.logout()

        respuesta = self._post({'full_name': 'Sin sesión'})

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('/accounts/login/', respuesta['Location'])

    def test_pos_muestra_buscador_y_alta_rapida(self):
        Customer.objects.create(
            full_name='Cliente con teléfono',
            document_type='DNI',
            document_number='11223344',
            phone='999888777',
        )

        respuesta = self.client.get(reverse('pos'))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'id="customerSearch"')
        self.assertContains(respuesta, 'id="newCustomerModal"')
        self.assertContains(respuesta, 'Nuevo cliente')
        self.assertContains(respuesta, 'data-phone="999888777"')
        self.assertContains(respuesta, 'data-doc-number="11223344"')
