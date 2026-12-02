"""Clienti committenti (Metodo v3): l'azienda produce per più clienti, ognuno con il suo flusso (es. DMG, ABB).

Ogni ordine appartiene a un committente. Il committente **predefinito** è quello usato quando non è indicato
(importazioni, dati storici, ordini creati da codice che non lo specifica).
"""

from __future__ import annotations

from django.db import models
from django.db.models import Q
from simple_history.models import HistoricalRecords

from metodo.core.models import ModelloTemporale


class Committente(ModelloTemporale):
    codice = models.CharField(
        "codice", max_length=20, unique=True, help_text="Breve e stabile, es. DMG o ABB (maiuscole, cifre, - e _)."
    )
    nome = models.CharField("nome", max_length=100)
    colore = models.CharField(
        "colore", max_length=7, default="#2f74f0", help_text="Per riconoscerlo a colpo d'occhio nel selettore."
    )
    predefinito = models.BooleanField(
        "predefinito", default=False, help_text="Usato quando il committente non è indicato (es. importazioni)."
    )
    attivo = models.BooleanField("attivo", default=True)
    # Funzioni accese o spente per questo cliente (solo le scelte diverse dal valore di base): vedi funzioni.py.
    funzioni = models.JSONField("funzioni attive", default=dict, blank=True)
    # Anagrafica: intestazione del destinatario nelle bolle (DDT) emesse da Metodo.
    ragione_sociale = models.CharField("ragione sociale", max_length=120, blank=True, default="")
    indirizzo = models.CharField("indirizzo", max_length=120, blank=True, default="")
    cap = models.CharField("CAP", max_length=10, blank=True, default="")
    citta = models.CharField("città", max_length=60, blank=True, default="")
    provincia = models.CharField("provincia", max_length=2, blank=True, default="")
    nazione = models.CharField("nazione", max_length=2, blank=True, default="IT")
    partita_iva = models.CharField("partita IVA", max_length=20, blank=True, default="")
    codice_fiscale = models.CharField("codice fiscale", max_length=20, blank=True, default="")
    # Destinazione della merce, se diversa dalla sede (es. il magazzino del cliente).
    dest_ragione_sociale = models.CharField("destinazione: presso", max_length=120, blank=True, default="")
    dest_indirizzo = models.CharField("destinazione: indirizzo", max_length=120, blank=True, default="")
    dest_cap = models.CharField("destinazione: CAP", max_length=10, blank=True, default="")
    dest_citta = models.CharField("destinazione: città", max_length=60, blank=True, default="")
    dest_provincia = models.CharField("destinazione: provincia", max_length=2, blank=True, default="")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "cliente committente"
        verbose_name_plural = "clienti committenti"
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(fields=["predefinito"], condition=Q(predefinito=True), name="un_solo_predefinito"),
        ]

    def __str__(self) -> str:
        return self.nome

    def anagrafica(self) -> dict[str, str]:
        """Intestazione del cliente per le bolle (fotografata nel DDT all'emissione)."""
        return {
            "ragione_sociale": self.ragione_sociale or self.nome,
            "indirizzo": self.indirizzo,
            "cap": self.cap,
            "citta": self.citta,
            "provincia": self.provincia,
            "nazione": self.nazione,
            "partita_iva": self.partita_iva,
            "codice_fiscale": self.codice_fiscale,
        }

    def destinazione(self) -> dict[str, str]:
        """Luogo di destinazione della merce, se diverso dalla sede ({} altrimenti)."""
        if not self.dest_indirizzo:
            return {}
        return {
            "ragione_sociale": self.dest_ragione_sociale or self.ragione_sociale or self.nome,
            "indirizzo": self.dest_indirizzo,
            "cap": self.dest_cap,
            "citta": self.dest_citta,
            "provincia": self.dest_provincia,
        }


def predefinito_id() -> int:
    """Default di ``Ordine.committente``: il predefinito (creato al primo uso se non esiste ancora)."""
    c = Committente.objects.filter(predefinito=True).first() or Committente.objects.order_by("pk").first()
    if c is None:
        c = Committente.objects.create(codice="CLIENTE", nome="Cliente", predefinito=True)
    return c.pk
