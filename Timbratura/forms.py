from django import forms
from .models import Timbratura

class TimbraturaForm(forms.ModelForm):
    class Meta:
        model = Timbratura
        fields = ['resource','location']