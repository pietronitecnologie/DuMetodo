from typing import Any

from django import forms

from metodo.configurazione import servizi as config

from .models import StatoOrdine

CATEGORIE = [
    ("", "Tutte"),
    ("fast", "Fast"),
    ("express", "Express"),
    ("standard", "Standard"),
    ("pulsanti", "Pulsanti (T)"),
    ("elettronica", "Elettronica (R)"),
    ("contolavoro", "Conto lavoro (CL)"),
]


class FiltriOrdiniForm(forms.Form):
    q = forms.CharField(label="Ordine", required=False, max_length=30)
    articolo = forms.CharField(label="Articolo", required=False, max_length=50)
    anno = forms.IntegerField(label="Anno", required=False, min_value=2000, max_value=2100)
    stato = forms.MultipleChoiceField(
        label="Stato", required=False, choices=StatoOrdine.choices, widget=forms.CheckboxSelectMultiple
    )
    aperti = forms.BooleanField(label="Solo aperti", required=False)
    # Dalla lista dei reparti: gli ordini assegnati a un reparto.
    reparto = forms.IntegerField(required=False, widget=forms.HiddenInput)
    categoria = forms.ChoiceField(label="Categoria", required=False, choices=CATEGORIE)
    scadenza_dal = forms.DateField(
        label="Scadenza dal", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    scadenza_al = forms.DateField(
        label="al", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    consegna_dal = forms.DateField(
        label="Consegna dal", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    consegna_al = forms.DateField(
        label="al", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )

    def ha_filtri(self) -> bool:
        """True se l'utente ha indicato almeno un criterio (la pagina parte vuota)."""
        return any(v not in (None, "", [], False) for v in self.cleaned_data.values())

    def reparto_scelto(self) -> Any:
        from metodo.core.models import Reparto

        v = self.cleaned_data.get("reparto") if hasattr(self, "cleaned_data") else None
        return Reparto.objects.filter(pk=v).first() if v else None

    def filtra(self, qs):  # type: ignore[no-untyped-def]
        d = self.cleaned_data
        if d.get("reparto"):
            qs = qs.filter(reparto_id=d["reparto"])
        if d.get("q"):
            qs = qs.filter(numero__icontains=d["q"].strip())
        if d.get("articolo"):
            qs = qs.filter(righe__articolo__icontains=d["articolo"].strip(), righe__stato="ATT").distinct()
        if d.get("anno"):
            qs = qs.filter(anno=d["anno"])
        if d.get("stato"):
            qs = qs.filter(stato__in=d["stato"])
        elif d.get("aperti"):
            qs = qs.aperti()
        categoria = d.get("categoria")
        if categoria == "fast":
            qs = qs.filter(_serie_del_cliente("ordini.serie_fast"))
        elif categoria == "express":
            qs = qs.filter(_serie_del_cliente("ordini.serie_express"))
        elif categoria == "standard":
            qs = qs.exclude(_serie_del_cliente("ordini.serie_fast")).exclude(_serie_del_cliente("ordini.serie_express"))
        elif categoria == "pulsanti":
            qs = qs.filter(appendice__icontains="T")
        elif categoria == "elettronica":
            qs = qs.filter(appendice__icontains="R")
        elif categoria == "contolavoro":
            qs = qs.filter(appendice__iexact="CL")
        if d.get("scadenza_dal"):
            qs = qs.filter(data_scadenza__gte=d["scadenza_dal"])
        if d.get("scadenza_al"):
            qs = qs.filter(data_scadenza__lte=d["scadenza_al"])
        if d.get("consegna_dal"):
            qs = qs.filter(data_consegna__gte=d["consegna_dal"])
        if d.get("consegna_al"):
            qs = qs.filter(data_consegna__lte=d["consegna_al"])
        return qs


class DividiRigaForm(forms.Form):
    qta = forms.DecimalField(label="Quantità da separare", min_value=0, decimal_places=3, max_digits=14)
    nuova_scadenza = forms.DateField(
        label="Scadenza della nuova riga",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )


class CambiaScadenzaForm(forms.Form):
    nuova = forms.DateField(
        label="Nuova scadenza",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control form-control-sm"}, format="%Y-%m-%d"),
    )
    motivo = forms.CharField(
        label="Motivo", max_length=500, widget=forms.TextInput(attrs={"class": "form-control form-control-sm"})
    )


def _serie_del_cliente(chiave: str) -> Any:
    """Metodo v3: Fast ed Express sono serie del singolo cliente (vuoto = il cliente non le ha)."""
    from django.db.models import Q

    from metodo.committenti.models import Committente

    q = Q(pk__in=[])
    for cid in Committente.objects.values_list("pk", flat=True):
        serie = (config.leggi(chiave, cid) or "").strip()
        if serie:
            q |= Q(committente_id=cid, serie__endswith=serie)
    return q
