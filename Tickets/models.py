from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


TICKET_STATES = [
    ("INS", "Inserito"),
    ("LAV", "In Lavorazione"),
    ("CLO", "Chiuso"),
]


class Ticket(models.Model):
    titolo = models.CharField(_("Titolo"), max_length=255)
    corpo = models.TextField(_("Corpo"), blank=True)

    mittente = models.CharField(_("Mittente"), max_length=255, blank=True)
    destinatari = models.TextField(_("Destinatari (To)"), blank=True)
    cc = models.TextField(_("CC"), blank=True)
    oggetto_mail = models.CharField(_("Oggetto Mail"), max_length=500, blank=True)

    # IMAP/email identifier to avoid duplicates
    message_id = models.CharField(_("Message-ID"), max_length=500, unique=True, null=True, blank=True)

    stato = models.CharField(_("Stato"), max_length=10, choices=TICKET_STATES, default="INS")

    data_inserimento = models.DateTimeField(_("Data Inserimento"), auto_now_add=True)
    data_lavorazione = models.DateTimeField(_("Inizio Lavorazione"), null=True, blank=True)
    data_chiusura = models.DateTimeField(_("Data Chiusura"), null=True, blank=True)

    # Geko-only fields, valorizzati prima della chiusura
    num_persone = models.PositiveIntegerField(_("Numero Persone"), null=True, blank=True)
    num_ore = models.DecimalField(_("Numero Ore"), max_digits=6, decimal_places=2, null=True, blank=True)

    ordine = models.CharField(_("Ordine"), max_length=100, blank=True)

    created_by = models.ForeignKey(
        User,
        verbose_name=_("Creato da"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tickets_created",
    )
    assigned_to = models.ForeignKey(
        User,
        verbose_name=_("Assegnato a"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tickets_assigned",
    )

    class Meta:
        ordering = ["-data_inserimento"]
        verbose_name = _("Ticket")
        verbose_name_plural = _("Ticket")

    def __str__(self):
        return f"#{self.pk} - {self.titolo}"

    def get_absolute_url(self):
        return reverse("ticket_detail", kwargs={"pk": self.pk})

    @property
    def tempo_lavorazione(self):
        """Durata tra inizio lavorazione e chiusura (o adesso)."""
        if not self.data_lavorazione:
            return None
        from django.utils import timezone
        end = self.data_chiusura or timezone.now()
        return end - self.data_lavorazione

    @property
    def tempo_totale(self):
        """Durata tra inserimento e chiusura (o adesso)."""
        from django.utils import timezone
        end = self.data_chiusura or timezone.now()
        return end - self.data_inserimento


class TicketReply(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        verbose_name=_("Ticket"),
        on_delete=models.CASCADE,
        related_name="replies",
    )
    user = models.ForeignKey(
        User,
        verbose_name=_("Utente"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    from_email = models.CharField(_("From"), max_length=255, blank=True)
    body = models.TextField(_("Messaggio"))
    data = models.DateTimeField(_("Data"), auto_now_add=True)
    is_email = models.BooleanField(_("Ricevuto via Email"), default=False)

    class Meta:
        ordering = ["data"]

    def __str__(self):
        author = self.user.username if self.user else (self.from_email or "?")
        return f"{author}: {self.body[:30]}"
