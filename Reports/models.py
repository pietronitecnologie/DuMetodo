from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from Plan.models import Resource

# Create your models here.

class gekoSAS_orders(models.Model):
    Per_rif = models.CharField(_("Anno Riferimento"), max_length=10, null=True, blank=True)
    Ser_num = models.CharField(_("Serial Number"), max_length=15, null=True, blank=True)
    Ord_num = models.CharField(_("Order Number"), max_length=15)
    Appendice = models.CharField(_("Code"), max_length=15, null=True, blank=True)
    Row_num = models.IntegerField(_("Numero Riga"), null=True, blank=True)
    Reg_date= models.DateField(_("Data Registrazione"), auto_now=False, auto_now_add=False)
    Cons_date= models.DateField(_("Data Consegna"),auto_now=False, auto_now_add=False, null=True, blank=True)
    Cod_art = models.CharField(_("Articolo"), max_length=50, null=True, blank=True)
    Variante = models.CharField(_("Variante"), max_length=15, null=True, blank=True)
    Quant = models.FloatField(_("Quantita"), null=True, blank=True)
    Prezzo = models.CharField(_("Prezzo"), max_length=10, null=True, blank=True)
    Sc_1 = models.CharField(_("Sconto 1"), max_length=10, null=True, blank=True)
    Sc_2 = models.CharField(_("Sconto 2"), max_length=10, null=True, blank=True)
    Sc_3 = models.CharField(_("Sconto 3"), max_length=10, null=True, blank=True)
    Sc_4 = models.CharField(_("Sconto 4"), max_length=10, null=True, blank=True)
    Sc_5 = models.CharField(_("Sconto 5"), max_length=10, null=True, blank=True)
    Sc_uni = models.CharField(_("Sconto"), max_length=10, null=True, blank=True)
    Prezzo_fin = models.CharField(_("Prezzo Finale"), max_length=10, null=True, blank=True)
    Arr_date = models.CharField(_("Arrival Date"), max_length=12, null=True, blank=True)
    Status = models.CharField(_("Stato"), max_length=15, null=True, blank=True)
    cons_geko = models.CharField(_("Consegna geko"), max_length=10, null=True, blank=True)
    note = models.TextField(_("Note"), null=True, blank=True)
    autnote = models.CharField(_("Auto Note"), max_length=40, null=True, blank=True)
    notedmg = models.TextField(_("Note DMG"), null=True, blank=True)
    autdmg = models.CharField(_("Auto DMG"), max_length=40, null=True, blank=True)
    rif_magazzino = models.CharField(_("Magazzino"), max_length=5, null=True, blank=True)
    rif_serie = models.CharField(_("Serie"), max_length=10, null=True, blank=True)
    cliente = models.CharField(_("Cliente"), max_length=10, null=True, blank=True)
    manca = models.IntegerField(_("Mancante"), null=True, blank=True)
    scorta = models.IntegerField(_("Scorta"), null=True, blank=True)
    cl = models.IntegerField(_("CL"),  null=True, blank=True)

    class Meta:
        verbose_name = _("gekoSAS_orders")
        verbose_name_plural = _("gekoSAS_orders")
        app_label = 'Reports'


    def __str__(self):
        return self.Ord_num or ''


    def get_absolute_url(self):
        return reverse("gekoSAS_orders_details", kwargs={"pk": self.pk})


class ListinoPrezzi(models.Model):
    codice = models.CharField(_("Codice"), max_length=50, null=True, blank=True)
    descrizione = models.CharField(_("Descrzione"), max_length=255, null=True, blank=True)
    listino = models.CharField(_("Listino"), max_length=50, null=True, blank=True)
    sconto = models.CharField(_("Sconto"), max_length=50, null=True, blank=True)
    prezzo_base = models.CharField(_("Prezzo Base"), max_length=50, null=True, blank=True)
    ricarico = models.CharField(_("Ricarico"), max_length=50, null=True, blank=True)
    prezzo = models.CharField(_("Prezzo"), max_length=50, null=True, blank=True)
    data_aggiornamento = models.CharField(_("Data Aggiornamento"), max_length=50, null=True, blank=True)

    class Meta:
        verbose_name = _("ListinoPrezzi")
        verbose_name_plural = _("ListinoPrezzis")

    def __str__(self):
        return self.codice

    def get_absolute_url(self):
        return reverse("ListinoPrezzi_detail", kwargs={"pk": self.pk})


class ResourcePayrollSettings(models.Model):
    resource = models.OneToOneField(Resource, verbose_name=_("Risorsa"), on_delete=models.CASCADE, related_name="payroll_settings")
    hourly_cost = models.DecimalField(_("Costo Orario"), max_digits=8, decimal_places=2, default=0.00)
    contracted_hours = models.DecimalField(_("Ore Contrattuali Giornaliere"), max_digits=5, decimal_places=2, default=8.00, help_text="Ore previste dal contratto per giorno lavorativo")
    travel_allowance = models.DecimalField(_("Contributo Trasferta Mensile"), max_digits=8, decimal_places=2, default=0.00, help_text="Importo mensile da scalare dal valore straordinario")
    meal_voucher_value = models.DecimalField(_("Valore Buono Pasto"), max_digits=6, decimal_places=2, default=8.00, help_text="Valore unitario del buono pasto in euro")
    hour_bank_balance = models.DecimalField(_("Saldo Banca Ore"), max_digits=8, decimal_places=2, default=0.00, help_text="Ore accumulate con il giustificativo Banca Ore, al netto degli utilizzi per Recupero Ore")
    percentuale_oraria = models.DecimalField(_("Percentuale Oraria"), max_digits=5, decimal_places=2, default=100.00, help_text="Percentuale di attività retribuita a ore (100 = interamente a ore, 0 = interamente a pezzo). Usata per pesare le ore nell'Analisi Produttività")

    class Meta:
        verbose_name = _("Configurazione Busta Paga")
        verbose_name_plural = _("Configurazioni Buste Paga")
        app_label = 'Reports'

    def __str__(self):
        return f"{self.resource.name} {self.resource.lastname} - €{self.hourly_cost}/h - {self.contracted_hours}h/giorno"

    def get_absolute_url(self):
        return reverse("ResourcePayrollSettings_detail", kwargs={"pk": self.pk})


class DayJustification(models.Model):
    JUSTIFICATION_CHOICES = [
        ('malattia', 'Malattia'),
        ('ferie', 'Ferie'),
        ('h104', 'H104'),
        ('festivo', 'Festivo'),
        ('permesso', 'Permesso'),
        ('assenza', 'Assenza'),
        ('non_organico', 'Non in Organico'),
        ('permesso_lutto', 'Permesso Lutto/Studio'),
        ('recupero_ore', 'Recupero Ore'),
        ('banca_ore', 'Banca Ore'),
    ]

    resource = models.ForeignKey(Resource, verbose_name=_("Risorsa"), on_delete=models.CASCADE, related_name='day_justifications')
    date = models.DateField(_("Data"))
    justification = models.CharField(_("Giustificativo"), max_length=20, choices=JUSTIFICATION_CHOICES)

    class Meta:
        unique_together = ('resource', 'date')
        verbose_name = _("Giustificativo Giornata")
        verbose_name_plural = _("Giustificativi Giornate")
        app_label = 'Reports'

    def __str__(self):
        return f"{self.resource} - {self.date} - {self.get_justification_display()}"
