from django.conf import settings
from django.db import models
from simple_history.models import HistoricalRecords

from metodo.committenti.models import predefinito_id


class OreLavorate(models.Model):
    """Correzione a mano delle ore lavorate in produzione in una settimana, per un cliente committente.

    Le ore arrivano dalle timbrature dei lavoratori del cliente; questa correzione le sostituisce per quella
    settimana (es. settimane prima delle timbrature). Servono a pezzi/ora, resa oraria ed efficienza."""

    settimana = models.DateField("settimana (lunedì)")
    committente = models.ForeignKey(
        "committenti.Committente",
        on_delete=models.PROTECT,
        related_name="+",
        default=predefinito_id,
        verbose_name="cliente committente",
    )
    ore = models.DecimalField(max_digits=10, decimal_places=2)
    note = models.CharField(max_length=200, blank=True, default="")
    aggiornato_il = models.DateTimeField(auto_now=True)
    aggiornato_da = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "ore lavorate"
        verbose_name_plural = "ore lavorate"
        ordering = ["-settimana"]
        constraints = [
            models.UniqueConstraint(fields=["settimana", "committente"], name="ore_lavorate_settimana_cliente"),
            models.CheckConstraint(condition=models.Q(ore__gte=0), name="ore_lavorate_non_negative"),
            models.CheckConstraint(condition=models.Q(settimana__week_day=2), name="ore_lavorate_di_lunedi"),
        ]

    def __str__(self) -> str:
        return f"{self.settimana:%d/%m/%Y}: {self.ore} h"
