from django import forms
from .models import Tracciabilita, Ordine, Linea
from Plan.models import Annunci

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


class AnnuncioForm(forms.ModelForm):
    class Meta:
        model = Annunci
        fields = ['date', 'description', 'active', 'permanente']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'id': 'id_description', 'class': 'd-none'}),
            'active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'permanente': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'date': 'Data Annuncio',
            'description': 'Testo Annuncio',
            'active': 'Attivo',
            'permanente': 'Non scade (sempre visibile finché attivo)',
        }

