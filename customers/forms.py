from django import forms
from .models import Customer


class QuickCustomerForm(forms.ModelForm):
    """Datos mínimos para dar de alta un cliente desde la caja.

    El resto de campos se completa después desde el módulo Clientes.
    """

    class Meta:
        model = Customer
        fields = [
            'full_name',
            'document_type',
            'document_number',
            'phone',
            'email',
        ]
        labels = {
            'full_name': 'Nombre',
            'document_type': 'Tipo de documento',
            'document_number': 'Número de documento',
            'phone': 'Teléfono',
            'email': 'Correo',
        }


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = [
            'full_name',
            'customer_type',
            'document_type',
            'document_number',
            'is_vip',
            'phone',
            'email',
            'address',
            'city',
            'notes',
            'is_active',
        ]
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre completo o Razón Social'}),
            'customer_type': forms.Select(attrs={'class': 'form-select'}),
            'document_type': forms.Select(attrs={'class': 'form-select'}),
            'document_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'DNI (8) o RUC (11)'}),
            'is_vip': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Teléfono'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Correo electrónico'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Dirección'}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ciudad'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Notas'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
