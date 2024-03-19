from django import forms
from .models import Tracciabilita

class TracciabilitaForm(forms.ModelForm):
    class Meta:
        model= Tracciabilita
        fields = "__all__"
        widgets = {
            "data_cst": forms.DateInput(attrs={'type': 'date'}),
        }
