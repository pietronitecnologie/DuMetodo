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


class CambiaOrdineForm(forms.Form):
    """Form per cambiare i dati identificativi di un ordine (numero, serie, appendice, scadenza),
    propagati poi a tutte le linee della commessa."""
    rif_ordine = forms.CharField(
        label="Numero Ordine",
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    serie = forms.CharField(
        label="Serie",
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    appendice = forms.CharField(
        label="Appendice",
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    data_scadenza = forms.DateField(
        label="Data Scadenza",
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        required=False,
    )
    motivo = forms.CharField(
        label="Motivo della Modifica",
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Inserire il motivo della modifica...'}),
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

