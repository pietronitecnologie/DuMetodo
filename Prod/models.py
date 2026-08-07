from enum import unique
from django.db import models
from django.forms import BooleanField, CharField
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.models import User
from Plan.models import Location, Asset
from django.urls import reverse
import datetime

LIST_STATUS = (
    ("INS", "Inserito"),
    ("LAV", "Lavorato con Mancanze"),
    ("CON", "Consegnato"),
    ("SPE", "In spedizione"),
    ('SPP', "Evasione Parziale"),
    ('ANN', "Annullato")
)

LIST_TEST = (
    ("CMP", "Campione"),
    ("100", "100%"),
    ("MIS", "Misura"),
)

LIST_UM = (
    ("EA", "Pezzi"),
    ("M", "Metri"),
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

class DocumentiTrasporto (models.Model):
    no_ddt = models.CharField(_("Numero dtt"), max_length=20, null=True, blank=True)
    data_ddt = models.DateField(_("Data dtt"), auto_now=False, auto_now_add=False, null=True, blank=True)
    data_inserimento = models.DateField(_("Data Inserimento"), auto_now=False, auto_now_add=True)
    rif_ordine = models.CharField(_("Riferimento"), max_length=50, null=True, blank=True)
    anno = models.CharField(_("Anno"), max_length=20, null=True, blank=True)
    appendice = models.CharField(_("Appendice"), max_length=20, null=True, blank=True)
    articolo = models.CharField(_("Articolo"), max_length=50)
    qta = models.FloatField(_("Quantita"))
    variante = models.CharField(_("Variante"), max_length=20, null=True, blank=True)
    cliente = models.CharField(_("Cliente"), max_length=20, null=True, blank=True)
    serie = models.CharField(_("Serie"), max_length=20, null=True, blank=True)
    n_riga = models.CharField(_("Numero Riga"), max_length=15, null=True, blank=True)
    inviato = models.BooleanField(_("Inviato a DMG"), default=False)
    def __str__(self):
        return self.rif_ordine + ": " +self.articolo or ''

    def get_absolute_url(self):
        return reverse("ddt_detail", kwargs={"pk": self.pk})

class Linea(models.Model):
    data_scadenza = models.DateField(_("Data Scadenza"), auto_now=False, auto_now_add=False, null=True, blank=True)
    data_inserimento = models.DateTimeField(_("Data Inserimento"), auto_now=False, auto_now_add=True)
    data_consegna = models.DateField(_("Data Consegna"), auto_now=False, auto_now_add=False, null=True, blank=True)
    rif_ordine = models.CharField(_("Riferimento"), max_length=50, null=True, blank=True)
    anno = models.CharField(_("Anno"), max_length=20, null=True, blank=True)
    appendice = models.CharField(_("Appendice"), max_length=20, null=True, blank=True)
    articolo = models.CharField(_("Articolo"), max_length=50)
    qta = models.FloatField(_("Quantita"))
    prezzo_ea = models.CharField(_("Prezzo"), max_length=10, null=True, blank=True)
    variante = models.CharField(_("Variante"), max_length=20, null=True, blank=True)
    sconto_1 = models.CharField(_("Sconto 1"), max_length=20, null=True, blank=True)
    sconto_2 = models.CharField(_("Sconto 2"), max_length=20, null=True, blank=True)
    sconto_3 = models.CharField(_("Sconto 3"), max_length=20, null=True, blank=True)
    sconto_4 = models.CharField(_("Sconto 4"), max_length=20, null=True, blank=True)
    sconto_5 = models.CharField(_("Sconto 5"), max_length=20, null=True, blank=True)
    sconto_uni = models.CharField(_("Sconto Unico"), max_length=20, null=True, blank=True)
    magazzino = models.CharField(_("Magazzino"), max_length=20, null=True, blank=True)
    cliente = models.CharField(_("Cliente"), max_length=20, null=True, blank=True)
    serie = models.CharField(_("Serie"), max_length=20, null=True, blank=True)
    n_riga = models.CharField(_("Numero Riga"), max_length=15, null=True, blank=True)
    evasione_parziale = models.BooleanField(_("Evasione Parziale"), null=True, blank=True)
    emessa_bolla = models.BooleanField(_("Bolla Emessa"), null=True, blank=True)
    blocca_linea = models.BooleanField(_("Blocca Linea"), null=True, blank=True)
    duplicata = models.BooleanField(_("Linea Duplicata"), null=True, blank=True)
    annullata = models.BooleanField(_("Linea Annullata"), null=True, blank=True)
    scorporato = models.BooleanField(_("Scorporato"), null=True, blank=True, default=False)
    def __str__(self):
        return self.articolo + ": " +str(self.qta) or ''

    def get_absolute_url(self):
        return reverse("Linea_detail", kwargs={"pk": self.pk})

    def prezzo_totale(self):
        n = self.prezzo_ea.replace(",",".").strip()
        fp_ea = float(n)
        return fp_ea * self.qta
    
    class Meta:
        indexes = [
            models.Index(fields=['rif_ordine', 'serie', 'appendice', 'anno'], name='idx_linea_ordine'),
            models.Index(fields=['data_scadenza'], name='idx_linea_dts'),
            models.Index(fields=['articolo'], name='idx_linea_art'),
            models.Index(fields=['annullata', 'duplicata', 'emessa_bolla'], name='idx_linea_flags'),
        ]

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
    codice = models.ForeignKey("Plan.Coding", verbose_name=_("Codice"), on_delete=models.DO_NOTHING, null=True, blank=True)
    linea = models.ForeignKey("Prod.Linea", verbose_name=_("Linea"), on_delete=models.DO_NOTHING,  null=True, blank=True)
    data_in = models.DateTimeField(_("Data Ingresso"), auto_now=False, auto_now_add=False, null=True, blank=True)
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
    data_consegna = models.DateField(_("Data Consegna"), auto_now=False, auto_now_add=False, null=True, blank=True)
    data_inserimento = models.DateTimeField(_("Data Inserimento"), auto_now=False, auto_now_add=True)
    data_scadenza = models.DateField(_("Data Scadenza"), auto_now=False, auto_now_add=False, null=True, blank=True)
    stato = models.CharField(_("Stato"), max_length=50, choices=LIST_STATUS, default="INS")
    urgenza = models.CharField(_("Urgenza"), max_length=50, choices=LIST_URGENZA, default="NRM")
    tipo = models.CharField(_("Tipo"), max_length=50, choices=LIST_TIPO, default="ASM")
    location = models.ForeignKey(Location, verbose_name=_("Reparto"), on_delete=models.DO_NOTHING, null=True, blank=True)
    note = models.ManyToManyField("Prod.Note", verbose_name=_("Note"), blank=True)
    rif_ordine = models.CharField(_("Riferimento"), max_length=50)
    anno = models.CharField(_("Anno"), max_length=20, null=True, blank=True)
    serie = models.CharField(_("Serie"), max_length=20, null=True, blank=True)
    appendice = models.CharField(_("Appendice"), max_length=20, null=True, blank=True)

    def __str__(self):
        if self.appendice != '0':
            return str(self.serie)+"."+str(self.rif_ordine)+"."+str(self.appendice)+"-"+str(self.anno)
        else:
            return str(self.serie)+"."+str(self.rif_ordine)+"-"+str(self.anno) or ''

    def get_absolute_url(self):
        return reverse("Ordine_detail", kwargs={"pk": self.pk})
    
    def tempo_produzione_teorico(self, articoli_filtro=None):
        """
        Calcola il tempo teorico di produzione in ore.
        Formula: somma(qta * prezzo_ea) / PREZZO_RESA_ORARIA
        Usa le annotazioni Django come nel tabulato settimanale.
        
        Args:
            articoli_filtro: Lista opzionale di articoli per filtrare il calcolo
        """
        from django.db.models import Q, Sum, F, FloatField, Value
        from django.db.models.functions import Cast, Replace
        
        try:
            # Recupera il valore della resa oraria
            resa_oraria = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
            fResa = float(resa_oraria.valore.replace(",", "."))
            
            if fResa == 0:
                return 0
            
            # Costruisci la query base
            query = Linea.objects.filter(
                rif_ordine=self.rif_ordine,
                anno=self.anno,
                serie=self.serie,
                appendice=self.appendice
            ).exclude(annullata=True).exclude(duplicata=True)
            
            # Applica il filtro sugli articoli se fornito
            if articoli_filtro is not None:
                query = query.filter(articolo__in=articoli_filtro)
            
            # Calcola usando annotazioni Django (stesso metodo del tabulato settimanale)
            risultato = query.annotate(
                prezzoFloat=Cast(Replace(F('prezzo_ea'), Value(","), Value(".")), FloatField()),
                prezzoLinea=F('qta') * F('prezzoFloat')
            ).aggregate(
                totale_prezzo=Sum('prezzoLinea')
            )
            
            totale_prezzo = risultato.get('totale_prezzo', 0) or 0
            
            if totale_prezzo > 0:
                tempo_ore = totale_prezzo / fResa
                return round(tempo_ore, 2)
            return 0
        
        except Configuration.DoesNotExist:
            # Configuration PREZZO_RESA_ORARIA non trovata
            return 0
        except (ValueError, ZeroDivisionError, AttributeError) as e:
            # Errore nel parsing o divisione per zero
            return 0
    
    class Meta:
        indexes = [
            models.Index(fields=['serie'], name='idx_ordine_serie'),
            models.Index(fields=['stato'], name='idx_ordine_stato'),
            models.Index(fields=['data_scadenza'], name='idx_ordine_dts'),
            models.Index(fields=['rif_ordine'], name='idx_ordine_rif'),
            models.Index(fields=['rif_ordine', 'serie', 'appendice', 'anno'], name='idx_ordine_key'),
        ]
    
class Tracciabilita(models.Model):
    stored_item = models.ForeignKey("Prod.Stored_Item", verbose_name=_("Item"), on_delete=models.DO_NOTHING, null=True, blank=True)
    rif_ordine = models.ForeignKey("Prod.Ordine", verbose_name=_("Ordine"), on_delete=models.SET_NULL, null=True, blank=True)
    data_inserimento = models.DateTimeField(_("Date"), auto_now=True, auto_now_add=False)
    data = models.DateTimeField(_("Data"), auto_now=False, auto_now_add=False, null=True, blank=True)
    chiave = models.CharField(_("Chiave"), max_length=50)
    valore = models.CharField(_("Valore"), max_length=50)
    location = models.ForeignKey(Location, verbose_name=_("Reparto"), on_delete=models.DO_NOTHING, null=True)
    asset = models.ForeignKey(Asset, verbose_name=_("Asset"), on_delete=models.DO_NOTHING, null=True, blank=True)
    
    def __str__(self):
        if self.rif_ordine:
            return self.rif_ordine.rif_ordine or self.chiave
        return self.chiave
    
    def get_absolute_url(self):
        return reverse("Tracciabilita_detail", kwargs={"pk": self.pk})

class Reclami(models.Model):
    codice = models.CharField(_("Identificativo"), max_length=50)
    articolo = models.CharField(_("Articolo"), max_length=50)
    ordine = models.CharField(_("Ordine"), max_length=50)
    data =  models.DateTimeField(_("Data"), auto_now=True, auto_now_add=False)
    reparto = models.ForeignKey(Location, verbose_name=_("Reparto"), on_delete=models.DO_NOTHING, null=True)
    note = models.TextField(_("Note"), null=True, blank=True)
    file = models.FileField(_("File"), upload_to="Reclami", max_length=100)

class ControlloQlta(models.Model):
    ordine = models.CharField(_("Ordine/Stock"), max_length=50, blank=True, null=True)
    codiceProdotto = models.CharField(_("Codice Prodotto"), max_length=50)
    check_rif = models.ForeignKey("Prod.Check", verbose_name=_("Tipo di Controllo"), on_delete=models.DO_NOTHING, null=True, blank=True)
    data_inserimento = models.DateTimeField(_("Date"), auto_now=False, auto_now_add=False)
    campione = models.CharField(_("Campione"), max_length=50)
    ko = models.CharField(_("Ko"), max_length=50)
    qtaInOrdine = models.CharField(_("Quantita in Ordine"), max_length=50, null=True, blank=True)

    def __str__(self):
        return self.ordine

    def get_absolute_url(self):
        return reverse("Tracciabilita_detail", kwargs={"pk": self.pk})

class WorkOrderTraccia(models.Model):
    traccia = models.ForeignKey("Prod.Tracciabilita", verbose_name=_("Traccia"), on_delete=models.DO_NOTHING, null=True)
    stato = models.CharField(_("Stato"), max_length=50, choices=LIST_WO_STATUS, default="OPN", null=True)
    risorsa = models.ForeignKey("Plan.Resource", verbose_name=_("Risorsa"), on_delete=models.DO_NOTHING, null=True)
    class Meta:
        verbose_name = _("WorkOrderTraccia")
        verbose_name_plural = _("WorkOrderTraccias")

    def __str__(self):
        return self.traccia.stored_item.codice.internalCode

    def get_absolute_url(self):
        return reverse("WorkOrderTraccia_detail", kwargs={"pk": self.pk})

class ProcessedEmail(models.Model):
    message_id = models.IntegerField(_("MessageId"), unique=True)
    subject  =  models.CharField(_("Oggetto"), max_length=250, null=True)
    data_inserimento = models.DateTimeField(_("Data inserimento"), auto_now=True, auto_now_add=False)
    
    def __str__(self):
        return self.subject
    
class Email(models.Model):
    message_id = models.CharField(max_length=255, unique=True)
    subject = models.CharField(max_length=255)
    body = models.TextField()
    
    def __str__(self):
        return self.subject

class Test(models.Model):
    nome = models.CharField(_("Nome"), max_length=50)
    descrizione = models.CharField(_("Descrizione"), max_length=50)
    tipo = models.CharField(_("Tipologia"), max_length=3, choices=LIST_TEST, default="CMP")
    misura_min = models.FloatField(_("Misura Minima"), blank=True, null=True)
    misura_max = models.FloatField(_("Misura Massima"), blank=True, null=True)
    percentuale = models.FloatField(_("Percentuale"), blank=True, null=True)
    checks = models.ManyToManyField("Prod.Check", verbose_name=_("Controlli"))
    checkDistinta = models.BooleanField(_("Controllo Distinta"), blank=True, null=True)
    checkDisegno = models.BooleanField(_("Controllo Disegno"), blank=True, null=True)

    def __str__(self):
        return self.nome

class Check(models.Model):
    nome = models.CharField(_("Nome"), max_length=50)
    descrizione = models.CharField(_("Descrizione"), max_length=50)

    def __str__(self):
        return self.nome

class Anagrafica(models.Model):
    articolo = models.CharField(_("Articolo"), max_length=50)
    location = models.ForeignKey("Plan.Location", verbose_name=_("Reparto di Competenza"), on_delete=models.DO_NOTHING, null=True, blank=True)
    um = models.CharField(_("Unita di Misura"), max_length=3, choices=LIST_UM, default="EA")
    prezzo = models.FloatField(_("Prezzo"), null=True, blank=True)
    #resources = models.ManyToManyField("Plan.Resource", verbose_name=_("Personale"), blank=True)
    risorsa_1 = models.ForeignKey("Plan.Resource", verbose_name=_("Risorsa Principale"), related_name="risorsa_1", on_delete=models.DO_NOTHING, null=True, blank=True)
    risorsa_2 = models.ForeignKey("Plan.Resource", verbose_name=_("Risorsa Backup"), related_name="risorsa_2", on_delete=models.DO_NOTHING, null=True, blank=True)
    risorsa_3 = models.ForeignKey("Plan.Resource", verbose_name=_("Risorsa Backup 2"), related_name="risorsa_3", on_delete=models.DO_NOTHING, null=True, blank=True)
    description = models.TextField(_("Descrizione"), null=True, blank=True)
    tabulato = models.CharField(
        _("Tabulato"),
        max_length=10,
        choices=[
            ("0", "Nessun Tabulato"),
            ("1", "Tabulato 1"),
            ("2", "Tabulato 2"),
            ("3", "Tabulato 3"),
            ("4", "Tabulato 4"),
            ("5", "Tabulato 5"),
        ],
        default="0",
        blank=True,
        null=True
    )
    prezzo_ricalcolato = models.FloatField(_("Prezzo Ricalcolato"), null=True, blank=True)
    data_prezzo = models.DateField(_("Data Prezzo"), auto_now=False, auto_now_add=False, null=True, blank=True)
    nuovo_articolo = models.BooleanField(_("Codice Nuovo"), default=True)
    
    def __str__(self):
        return self.articolo

class FileOrdini(models.Model):
    file = models.FileField(upload_to='file/')
    rif_ordine = models.CharField(_("Riferimento"), max_length=50)
    anno = models.CharField(_("Anno"), max_length=20, null=True, blank=True)
    serie = models.CharField(_("Serie"), max_length=20, null=True, blank=True)
    appendice = models.CharField(_("Appendice"), max_length=20, null=True, blank=True)
    data_inserimento = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.serie}-{self.rif_ordine}-{self.appendice}-{self.anno}"
    
class Errori(models.Model):
    name = models.CharField(_("Nome"), max_length=50)
    testo = models.TextField(_("Testo Errore"))
    rif_ordine = models.CharField(_("Ordine"), max_length=50)
    serie = models.CharField(_("Serie"), max_length=50)
    appendice = models.CharField(_("Appendice"), max_length=50)
    anno = models.CharField(_("Anno"), max_length=50)
    data_errore = models.DateTimeField(_("Data Errore"), auto_now=False, auto_now_add=True)
    accettato = models.BooleanField(_("Accettato"), default=False)
    
    class Meta:
        verbose_name = _("Errori")
        verbose_name_plural = _("Erroris")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("Errori_detail", kwargs={"pk": self.pk})


class CodiceComponente(models.Model):
    """Anagrafica centralizzata dei codici componente"""
    codice = models.CharField(_("Codice"), max_length=50)
    variante = models.CharField(_("Variante"), max_length=20, blank=True, null=True)
    descrizione = models.TextField(_("Descrizione"), blank=True, null=True)
    um = models.CharField(_("Unità di Misura"), max_length=3, choices=LIST_UM, default="EA")
    prezzo_medio = models.FloatField(_("Prezzo Medio"), blank=True, null=True)
    fornitore = models.CharField(_("Fornitore Principale"), max_length=100, blank=True, null=True)
    note = models.TextField(_("Note"), blank=True, null=True)
    attivo = models.BooleanField(_("Attivo"), default=True)
    data_creazione = models.DateTimeField(_("Data Creazione"), auto_now_add=True)
    data_modifica = models.DateTimeField(_("Data Modifica"), auto_now=True)

    class Meta:
        verbose_name = _("Codice Componente")
        verbose_name_plural = _("Codici Componente")
        unique_together = ['codice', 'variante']
        ordering = ['codice', 'variante']

    def __str__(self):
        if self.variante:
            return f"{self.codice}.{self.variante}"
        return self.codice
    
    def get_absolute_url(self):
        return reverse("CodiceComponente_detail", kwargs={"pk": self.pk})


class Inventario(models.Model):
    componente = models.ForeignKey("Prod.CodiceComponente", verbose_name=_("Componente"), on_delete=models.CASCADE, null=True, blank=True)
    # Campi legacy - mantenuti per compatibilità durante la migrazione
    articolo = models.CharField(_("Articolo"), max_length=50, null=True, blank=True)
    variante = models.CharField(_("Variante"), max_length=50, null=True, blank=True)
    qta = models.FloatField(_("Quantita"))
    data = models.DateTimeField(_("Data"), auto_now=False, auto_now_add=False)

    class Meta:
        verbose_name = _("Inventario")
        verbose_name_plural = _("Inventarios")

    def __str__(self):
        if self.componente:
            return str(self.componente)
        return self.articolo or "N/A"

    def get_absolute_url(self):
        return reverse("Inventario_detail", kwargs={"pk": self.pk})

class RichiesteMateriali(models.Model):

    codice = models.CharField(_("Codice"), max_length=50)
    variante = models.CharField(_("Variante"), max_length=50, null=True, blank=True)
    data_richiesta = models.DateField(_("Data Richuesta"), auto_now=False, auto_now_add=False)
    data_ricezione = models.DateField(_("Data Ricezione"), auto_now=False, auto_now_add=False, null=True, blank=True)
    numero_richieste = models.IntegerField(_("Numero Richieste"), null=True, blank=True)
    mail_inviata_1 = models.BooleanField(_("Mail Inviata 1"))
    mail_inviata_2 = models.BooleanField(_("Mail Inviata 2"))
    mail_inviata_3 = models.BooleanField(_("Mail Inviata 3"))
    materiale_ricevuto = models.BooleanField(_("Materiale Ricevuto"))
    reparto = models.ForeignKey("Plan.Location", verbose_name=_("Reparto"), on_delete=models.DO_NOTHING)
    materiale_urgente = models.BooleanField(_("Materiale Urgente"))
    
    class Meta:
        verbose_name = _("RichiesteMateriali")
        verbose_name_plural = _("RichiesteMaterialis")

    def __str__(self):
        return f"{self.codice} - {self.data_richiesta}"

    def get_absolute_url(self):
        return reverse("RichiesteMateriali_detail", kwargs={"pk": self.pk})


class SentEmail(models.Model):
    subject = models.CharField(max_length=255)
    body = models.TextField()
    from_address = models.EmailField()
    to_address = models.EmailField()
    cc_address = models.CharField(max_length=500, blank=True, null=True)
    reply_address = models.EmailField(blank=True, null=True)
    sent_at = models.DateTimeField(auto_now_add=True)
    attachment_path = models.CharField(max_length=512, blank=True, null=True)
    attachment_name = models.CharField(max_length=255, blank=True, null=True)
    success = models.BooleanField(default=False)
    error_message = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.subject} to {self.to_address} at {self.sent_at}"


class DDTIngresso(models.Model):
    numero_ddt = models.CharField(_("Numero DDT"), max_length=50, blank=True, null=True)
    data_ddt = models.DateField(_("Data DDT"), auto_now=False, auto_now_add=False, blank=True, null=True)
    fornitore = models.CharField(_("Fornitore"), max_length=100, blank=True, null=True)
    data_elaborazione = models.DateTimeField(_("Data Elaborazione"), auto_now_add=True)
    foto_originale = models.ImageField(_("Foto DDT"), upload_to='ddt_ingresso/', blank=True, null=True)
    foto_binaria = models.ImageField(_("Foto Binaria (Elaborata)"), upload_to='ddt_ingresso/binarie/', blank=True, null=True)
    elaborato = models.BooleanField(_("Elaborato"), default=False)
    errore_elaborazione = models.TextField(_("Errore Elaborazione"), blank=True, null=True)
    utente = models.ForeignKey(User, verbose_name=_("Utente"), on_delete=models.CASCADE)

    class Meta:
        verbose_name = _("DDT Ingresso")
        verbose_name_plural = _("DDT Ingresso")

    def __str__(self):
        return f"DDT {self.numero_ddt or 'N/A'} - {self.fornitore or 'N/A'}"


class MaterialeIngresso(models.Model):
    ddt = models.ForeignKey(DDTIngresso, verbose_name=_("DDT"), on_delete=models.CASCADE, related_name='materiali')
    codice = models.CharField(_("Codice"), max_length=50)
    variante = models.CharField(_("Variante"), max_length=20, blank=True, null=True)
    descrizione = models.CharField(_("Descrizione"), max_length=200, blank=True, null=True)
    quantita = models.FloatField(_("Quantità"))
    unita_misura = models.CharField(_("Unità di Misura"), max_length=10, blank=True, null=True)
    prezzo_unitario = models.DecimalField(_("Prezzo Unitario"), max_digits=10, decimal_places=2, blank=True, null=True)
    data_ingresso = models.DateField(_("Data Ingresso"), auto_now=False, auto_now_add=False)
    verificato = models.BooleanField(_("Verificato"), default=False)
    note = models.TextField(_("Note"), blank=True, null=True)

    class Meta:
        verbose_name = _("Materiale Ingresso")
        verbose_name_plural = _("Materiali Ingresso")

    def __str__(self):
        return f"{self.codice} - {self.quantita} {self.unita_misura or ''}"


class DistintaBase(models.Model):
    """Modello per gestire le distinte base dei prodotti finiti"""
    codice_padre = models.CharField(_("Codice Prodotto Finito"), max_length=50)
    variante = models.CharField(_("Variante"), max_length=20, blank=True, null=True)
    descrizione = models.TextField(_("Descrizione"), blank=True, null=True)
    data_creazione = models.DateTimeField(_("Data Creazione"), auto_now_add=True)
    data_modifica = models.DateTimeField(_("Data Modifica"), auto_now=True)
    utente_creazione = models.ForeignKey(User, verbose_name=_("Utente Creazione"), on_delete=models.SET_NULL, null=True, blank=True, related_name='distinte_create')
    utente_modifica = models.ForeignKey(User, verbose_name=_("Utente Modifica"), on_delete=models.SET_NULL, null=True, blank=True, related_name='distinte_modificate')
    attiva = models.BooleanField(_("Distinta Attiva"), default=True)
    note = models.TextField(_("Note"), blank=True, null=True)

    class Meta:
        verbose_name = _("Distinta Base")
        verbose_name_plural = _("Distinte Base")
        unique_together = ['codice_padre', 'variante']
        ordering = ['-data_creazione']

    def __str__(self):
        if self.variante:
            return f"{self.codice_padre}.{self.variante}"
        return self.codice_padre
    
    def get_absolute_url(self):
        return reverse("DistintaBase_detail", kwargs={"pk": self.pk})


class ComponenteDistinta(models.Model):
    """Modello per i componenti di una distinta base"""
    distinta = models.ForeignKey(DistintaBase, verbose_name=_("Distinta Base"), on_delete=models.CASCADE, related_name='componenti')
    componente = models.ForeignKey("Prod.CodiceComponente", verbose_name=_("Componente"), on_delete=models.CASCADE, null=True, blank=True)
    # Campi legacy - mantenuti per compatibilità durante la migrazione
    codice_componente = models.CharField(_("Codice Componente"), max_length=50, null=True, blank=True)
    variante = models.CharField(_("Variante"), max_length=20, blank=True, null=True)
    quantita = models.FloatField(_("Quantità"))
    um = models.CharField(_("Unità di Misura"), max_length=3, choices=LIST_UM, default="EA")
    posizione = models.IntegerField(_("Posizione"), default=0, help_text="Ordine di visualizzazione")
    note = models.TextField(_("Note"), blank=True, null=True)

    class Meta:
        verbose_name = _("Componente Distinta")
        verbose_name_plural = _("Componenti Distinta")
        ordering = ['distinta', 'posizione', 'codice_componente']

    def __str__(self):
        if self.componente:
            return f"{self.componente} - Q.tà: {self.quantita}"
        # Fallback per dati legacy
        if self.variante:
            return f"{self.codice_componente}.{self.variante} - Q.tà: {self.quantita}"
        return f"{self.codice_componente} - Q.tà: {self.quantita}"


class StoricoScadenza(models.Model):
    """Modello per tracciare lo storico delle modifiche alle date di scadenza"""
    # Relazioni polymorphic - una delle due deve essere valorizzata
    ordine = models.ForeignKey("Prod.Ordine", verbose_name=_("Ordine"), on_delete=models.CASCADE, null=True, blank=True, related_name='storico_scadenze')
    linea = models.ForeignKey("Prod.Linea", verbose_name=_("Linea"), on_delete=models.CASCADE, null=True, blank=True, related_name='storico_scadenze')
    
    # Date
    data_scadenza_precedente = models.DateField(_("Data Scadenza Precedente"), auto_now=False, auto_now_add=False)
    data_scadenza_nuova = models.DateField(_("Data Scadenza Nuova"), auto_now=False, auto_now_add=False)
    data_modifica = models.DateTimeField(_("Data Modifica"), auto_now_add=True)
    
    # Tracciamento
    utente = models.ForeignKey(User, verbose_name=_("Utente"), on_delete=models.SET_NULL, null=True)
    motivo = models.TextField(_("Motivo del Posticipo"), blank=True, null=True)
    
    class Meta:
        verbose_name = _("Storico Scadenza")
        verbose_name_plural = _("Storico Scadenze")
        ordering = ['-data_modifica']
    
    def __str__(self):
        if self.ordine:
            return f"{self.ordine} - {self.data_scadenza_precedente} → {self.data_scadenza_nuova}"
        elif self.linea:
            return f"Linea {self.linea.n_riga} - {self.data_scadenza_precedente} → {self.data_scadenza_nuova}"


LIST_ESITO = (
    ("POS", "Positivo"),
    ("NEG", "Negativo"),
)

LIST_PRODOTTI_DISPLAY = (
    ("RAFFAELLO28", "Raffaello2.8"),
)


class DisplayTest(models.Model):
    """Modello per tracciare i test dei display"""
    prodotto = models.CharField(_("Prodotto"), max_length=50, choices=LIST_PRODOTTI_DISPLAY, default="RAFFAELLO28")
    sito = models.CharField(_("Sito"), max_length=100)
    articolo = models.CharField(_("Articolo"), max_length=100)
    esito = models.CharField(_("Esito"), max_length=3, choices=LIST_ESITO)
    fw = models.CharField(_("FW"), max_length=50, blank=True, null=True)
    lotto = models.CharField(_("Lotto"), max_length=50, blank=True, null=True)
    data = models.DateField(_("Data"), auto_now=False, auto_now_add=False)
    note = models.TextField(_("Note"), blank=True, null=True)
    data_inserimento = models.DateTimeField(_("Data Inserimento"), auto_now_add=True)
    utente = models.ForeignKey(User, verbose_name=_("Utente"), on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        verbose_name = _("Test Display")
        verbose_name_plural = _("Test Display")
        ordering = ['-data', '-data_inserimento']
    
    def __str__(self):
        return f"{self.prodotto} - {self.articolo} - {self.data}"
    
    def get_absolute_url(self):
        return reverse("DisplayTest_detail", kwargs={"pk": self.pk})
        return f"Modifica del {self.data_modifica}"
    
    def get_absolute_url(self):
        return reverse("StoricoScadenza_detail", kwargs={"pk": self.pk})