from datetime import date

from django import forms

from mype_core.patterns.decorator import EmpaqueRegaloDecorator


class PedidoForm(forms.Form):
    """Datos que el cliente llena para hacer su pedido."""

    TIPOS_DOCUMENTO = [
        ('DNI', 'DNI'),
        ('RUC', 'RUC (para factura)'),
        ('CE', 'Carnet de Extranjería'),
    ]
    METODOS_PAGO = [
        ('bank_transfer', 'Transferencia, Yape o Plin'),
        ('cash', 'Efectivo al recibir'),
    ]

    nombre_completo = forms.CharField(label='Nombre completo o razón social', max_length=200)
    tipo_documento = forms.ChoiceField(label='Tipo de documento', choices=TIPOS_DOCUMENTO)
    numero_documento = forms.CharField(label='Número de documento', max_length=20)
    telefono = forms.CharField(label='Celular', max_length=20)
    email = forms.EmailField(label='Correo (opcional)', required=False)

    direccion_entrega = forms.CharField(label='Dirección de entrega', max_length=300)
    fecha_entrega = forms.DateField(
        label='Fecha de entrega',
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    dedicatoria = forms.CharField(
        label='Dedicatoria para la tarjeta (opcional)', required=False, max_length=300,
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Ej. ¡Feliz cumpleaños, mamá! Te quiero mucho.'}),
    )
    empaque_regalo = forms.BooleanField(
        label=f'Agregar empaque de regalo (+ S/ {EmpaqueRegaloDecorator.TARIFA_DEFECTO})',
        required=False,
    )
    metodo_pago = forms.ChoiceField(label='¿Cómo vas a pagar?', choices=METODOS_PAGO, widget=forms.RadioSelect)

    def clean_numero_documento(self):
        return self.cleaned_data['numero_documento'].strip()

    def clean_telefono(self):
        telefono = self.cleaned_data['telefono'].replace(' ', '')
        if not telefono.lstrip('+').isdigit() or len(telefono) < 7:
            raise forms.ValidationError('Escribe un número de celular válido.')
        return telefono

    def clean_fecha_entrega(self):
        fecha = self.cleaned_data['fecha_entrega']
        if fecha < date.today():
            raise forms.ValidationError('La fecha de entrega no puede ser en el pasado.')
        return fecha

    def clean(self):
        datos = super().clean()
        tipo = datos.get('tipo_documento')
        numero = datos.get('numero_documento', '')
        if tipo == 'DNI' and (not numero.isdigit() or len(numero) != 8):
            self.add_error('numero_documento', 'El DNI debe tener 8 dígitos.')
        if tipo == 'RUC' and (not numero.isdigit() or len(numero) != 11):
            self.add_error('numero_documento', 'El RUC debe tener 11 dígitos.')
        return datos