from django import forms
from .models import Tracciabilita, Ordine, Linea

class TracciabilitaForm(forms.ModelForm):
    class Meta:
        model= Tracciabilita
        fields = "__all__"
        widgets = {
            "data_cst": forms.DateInput(attrs={'type': 'date'}),
        }


class PosticipoScadenzaOrdineForm(forms.Form):
    """Form per posticipare la data di scadenza di un ordine"""
    nuova_data_scadenza = forms.DateField(
        label="Nuova Data Scadenza",
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        required=True
    )
    motivo = forms.CharField(
        label="Motivo del Posticipo",
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Inserire il motivo del posticipo...'}),
        required=False
    )

