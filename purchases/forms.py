from django import forms
from .models import Purchase


class PurchaseForm(forms.ModelForm):
    class Meta:
        model = Purchase
        fields = ['supplier', 'notes', 'payment_status']
        widgets = {
            'supplier': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'payment_status': forms.Select(attrs={'class': 'form-select'}),
        }


class PurchaseItemForm(forms.Form):
    product = forms.IntegerField(widget=forms.HiddenInput)
    quantity = forms.IntegerField(min_value=1, widget=forms.NumberInput(attrs={'class': 'form-control form-control-sm'}))
    unit_price = forms.DecimalField(max_digits=12, decimal_places=2, widget=forms.NumberInput(attrs={'class': 'form-control form-control-sm'}))
    discount = forms.DecimalField(max_digits=5, decimal_places=2, required=False, initial=0)
    tax_rate = forms.DecimalField(max_digits=5, decimal_places=2, required=False, initial=0)
