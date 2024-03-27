from django.db import models
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.models import User
from Plan.models import Location, Asset
from django.urls import reverse

LIST_STATUS = (
    ("INS", "Inserito"),
    ("LAV", "Lavorazione"),
    ("CON", "Consegnato"),
    ("RIT", "Ritardo"),
    ("BLC", "Bloccato"),
)

LIST_WO_STATUS = (
    ("OPN", "Aperto"),
    ("CLS", "Chiuso"),
)

LIST_URGENZA = (
    ("NRM", "Normale"),
    ("ALT", "Alta"),
    ("24", "24 Ore"),
)

LIST_TIPO = (
    ("ASM", "Assemblaggio"),
    ("PM", "Project Management"),
    ("CMS", "Commissioning"),
    ("SRV", "Servizio"),
    ("ING", "Ingegneria"),
    ("TRA", "Trasporto"),
    ("PUL", "Pulizia"),
)
# Create your models here.
''' 
+---------------+--------------+------+-----+---------+----------------+
| Field         | Type         | Null | Key | Default | Extra          |
+---------------+--------------+------+-----+---------+----------------+
| id            | double       | NO   | PRI | NULL    | auto_increment |
| Per_rif       | varchar(10)  | YES  | MUL | NULL    |                |
| Ser_num       | varchar(15)  | YES  |     | NULL    |                |
| Ord_num       | varchar(15)  | NO   | MUL | NULL    |                |
| Appendice     | varchar(15)  | YES  |     | NULL    |                |
| Row_num       | int(11)      | NO   |     | NULL    |                |
| Reg_date      | date         | NO   |     | NULL    |                |
| Cons_date     | date         | YES  | MUL | NULL    |                |
| Cod_art       | varchar(50)  | NO   |     | NULL    |                |
| Variante      | varchar(15)  | YES  |     | NULL    |                |
| Quant         | double       | NO   |     | NULL    |                |
| Prezzo        | varchar(10)  | YES  |     | NULL    |                |
| Sc_1          | varchar(10)  | YES  |     | NULL    |                |
| Sc_2          | varchar(10)  | YES  |     | NULL    |                |
| Sc_3          | varchar(10)  | YES  |     | NULL    |                |
| Sc_4          | varchar(10)  | YES  |     | NULL    |                |
| Sc_5          | varchar(10)  | YES  |     | NULL    |                |
| Sc_uni        | varchar(10)  | YES  |     | NULL    |                |
| Prezzo_fin    | varchar(10)  | YES  |     | NULL    |                |
| Arr_date      | varchar(12)  | NO   |     | NULL    |                |
| Status        | varchar(15)  | NO   |     | NULL    |                |
| cons_geko     | varchar(10)  | YES  |     | NULL    |                |
| note          | varchar(500) | YES  |     | NULL    |                |
| autnote       | varchar(40)  | YES  |     | NULL    |                |
| notedmg       | varchar(300) | YES  |     | NULL    |                |
| autdmg        | varchar(40)  | YES  |     | NULL    |                |
| rif_magazzino | varchar(5)   | YES  |     | NULL    |                |
| rif_serie     | varchar(10)  | YES  |     | NULL    |                |
| cliente       | varchar(10)  | YES  |     | NULL    |                |
| manca         | int(11)      | NO   |     | 0       |                |
| scorta        | int(11)      | NO   |     | 0       |                |
| cl            | int(11)      | NO   |     | 0       |                |
+---------------+--------------+------+-----+---------+----------------+
'''
class ExtraFields(models.Model):
    variante = models.CharField(_("Variante"), max_length=10, null=True, blank=True)
    sconto_2 = models.CharField(_("Sconto 1"), max_length=10, null=True, blank=True)
    sconto_2 = models.CharField(_("Sconto 2"), max_length=10, null=True, blank=True)
    sconto_3 = models.CharField(_("Sconto 3"), max_length=10, null=True, blank=True)
    sconto_4 = models.CharField(_("Sconto 4"), max_length=10, null=True, blank=True)
    sconto_5 = models.CharField(_("Sconto 5"), max_length=10, null=True, blank=True)
    sconto_uni = models.CharField(_("Sconto Unico"), max_length=10, null=True, blank=True)
    magazzino = models.CharField(_("Magazzino"), max_length=20, null=True, blank=True)
    cliente = models.CharField(_("Cliente"), max_length=20, null=True, blank=True)
    serie = models.CharField(_("Serie"), max_length=20, null=True, blank=True)

    def __str__(self):
        return self.variante or ''

    def get_absolute_url(self):
        return reverse("ExtraFields_detail", kwargs={"pk": self.pk})

class Linea(models.Model):
    articolo = models.CharField(_("Articolo"), max_length=50)
    qta = models.FloatField(_("Quantita"))
    prezzo_ea = models.FloatField(_("Prezzo Unitario"))
    extra = models.ForeignKey(ExtraFields, verbose_name=_("Extra"), on_delete=models.CASCADE, null=True)

    def __str__(self):
        return self.articolo or ''

    def get_absolute_url(self):
        return reverse("Linea_detail", kwargs={"pk": self.pk})

class Configuration(models.Model):
    chiave =models.CharField(_("Chiave"), max_length=50)
    valore = models.CharField(_("Valore"), max_length=50)
    class Meta:
        verbose_name = _("Configuration")
        verbose_name_plural = _("Configurations")

    def __str__(self):
        return self.chiave

    def get_absolute_url(self):
        return reverse("Configuration_detail", kwargs={"pk": self.pk})


class Stored_Item(models.Model):
    codice = models.ForeignKey("Plan.Coding", verbose_name=_("Codice"), on_delete=models.CASCADE, null=True)
    linea = models.ForeignKey("Prod.Linea", verbose_name=_("Linea"), on_delete=models.CASCADE)
    data_in = models.DateTimeField(_("Data Ingresso"), auto_now=False, auto_now_add=False)
    data_out = models.DateTimeField(_("Data Uscita"), auto_now=False, auto_now_add=False, null=True, blank=True)
    
    def __str__(self):
        return self.codice.internalCode or ''

    def get_absolute_url(self):
        return reverse("Stored_Item_detail", kwargs={"pk": self.pk})

class Note(models.Model):
    user = models.ForeignKey(User, verbose_name=_("Utente"), on_delete=models.CASCADE)
    data = models.DateTimeField(_("Data"), auto_now=True, auto_now_add=False)
    testo = models.TextField(_("Testo"))
    
    def __str__(self):
        return self.user.username + " - " + self.testo[:15] or ''

    def get_absolute_url(self):
        return reverse("Note_detail", kwargs={"pk": self.pk})

class File(models.Model):
    nome = models.CharField(_("Filename"), max_length=50)
    file = models.FileField(_("File"), upload_to=None, max_length=100)

    def __str__(self):
        return self.nome or ''

    def get_absolute_url(self):
        return reverse("File_detail", kwargs={"pk": self.pk})
    
class Ordine(models.Model):
    linee = models.ManyToManyField("Prod.Linea", verbose_name=_("Linee"))
    data_consegna = models.DateField(_("Data Consegna"), auto_now=False, auto_now_add=False, null=True, blank=True)
    data_inserimento = models.DateTimeField(_("Data Inserimento"), auto_now=True, auto_now_add=False)
    data_scadenza = models.DateField(_("Data Scadenza"), auto_now=False, auto_now_add=False)
    stato = models.CharField(_("Stato"), max_length=50, choices=LIST_STATUS, default="INS")
    urgenza = models.CharField(_("Urgenza"), max_length=50, choices=LIST_URGENZA, default="NRM")
    tipo = models.CharField(_("Stato"), max_length=50, choices=LIST_TIPO, default="ASM")
    location = models.ForeignKey(Location, verbose_name=_("Reparto"), on_delete=models.CASCADE, null=True)
    note = models.ManyToManyField("Prod.Note", verbose_name=_("Note"), blank=True)
    rif_ordine = models.CharField(_("Riferimento"), max_length=50, unique=True)
    anno = models.CharField(_("Anno"), max_length=4)

    def __str__(self):
        return self.rif_ordine or ''

    def get_absolute_url(self):
        return reverse("Ordine_detail", kwargs={"pk": self.pk})
    
class Tracciabilita(models.Model):
    stored_item = models.ForeignKey("Prod.Stored_Item", verbose_name=_("Item"), on_delete=models.CASCADE, null=True, blank=True)
    rif_ordine = models.ForeignKey("Prod.Ordine", verbose_name=_("Ordine"), on_delete=models.CASCADE, null=True, blank=True)
    data_inserimento = models.DateTimeField(_("Date"), auto_now=True, auto_now_add=False)
    data = models.DateTimeField(_("Data"), auto_now=False, auto_now_add=False, null=True, blank=True)
    chiave = models.CharField(_("Chiave"), max_length=50)
    valore = models.CharField(_("Valore"), max_length=50)
    location = models.ForeignKey(Location, verbose_name=_("Reparto"), on_delete=models.CASCADE)
    asset = models.ForeignKey(Asset, verbose_name=_("Asset"), on_delete=models.CASCADE, null=True, blank=True)
    
    def __str__(self):
        return self.stored_item.codice.internalCode or self.rif_ordine.rif_ordine or self.chiave

    def get_absolute_url(self):
        return reverse("Tracciabilita_detail", kwargs={"pk": self.pk})
    
class WorkOrderTraccia(models.Model):
    traccia = models.ForeignKey("Prod.Tracciabilita", verbose_name=_("Traccia"), on_delete=models.CASCADE)
    stato = models.CharField(_("Stato"), max_length=50, choices=LIST_WO_STATUS, default="OPN", null=True)
    risorsa = models.ForeignKey("Plan.Resource", verbose_name=_("Risorsa"), on_delete=models.CASCADE, null=True)
    class Meta:
        verbose_name = _("WorkOrderTraccia")
        verbose_name_plural = _("WorkOrderTraccias")

    def __str__(self):
        return self.traccia.stored_item.codice.internalCode

    def get_absolute_url(self):
        return reverse("WorkOrderTraccia_detail", kwargs={"pk": self.pk})
    