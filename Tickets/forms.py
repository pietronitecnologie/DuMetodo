from django import forms
from .models import Ticket, TicketReply


class TicketReplyForm(forms.ModelForm):
    class Meta:
        model = TicketReply
        fields = ["body"]
        widgets = {
            "body": forms.Textarea(attrs={"rows": 3, "class": "form-control", "placeholder": "Scrivi un messaggio..."}),
        }


class TicketCloseForm(forms.ModelForm):
    """Form mostrato in chiusura per utenti Geko."""

    class Meta:
        model = Ticket
        fields = ["num_persone", "num_ore"]
        widgets = {
            "num_persone": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "num_ore": forms.NumberInput(attrs={"class": "form-control", "step": "0.25", "min": 0}),
        }


class TicketLinkOrdineForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["ordine"]
        widgets = {
            "ordine": forms.TextInput(attrs={"class": "form-control", "placeholder": "Riferimento ordine"}),
        }


class TicketCreateForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["titolo", "corpo", "mittente", "destinatari", "cc", "ordine"]
        widgets = {
            "titolo": forms.TextInput(attrs={"class": "form-control"}),
            "corpo": forms.Textarea(attrs={"class": "form-control", "rows": 6}),
            "mittente": forms.TextInput(attrs={"class": "form-control"}),
            "destinatari": forms.TextInput(attrs={"class": "form-control"}),
            "cc": forms.TextInput(attrs={"class": "form-control"}),
            "ordine": forms.TextInput(attrs={"class": "form-control"}),
        }
