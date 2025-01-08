from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.models import User

TIPO_QUALIFICHE = [
        ('OS', "Opeario Specializzato"),
        ("OQ", "Opearaio Qualificato"),
        ("CC", "Capocantiere"),
        ("OP", "Opeario"),
        ("SA", "Saldatore"),
        ("SW", "Softwerista"),
        ("ST", "Strumentista"),
    ]

TIPO_PRESTAZIONE = [
        ('EC', "Economia"),
        ("CP", "A Corpo"),
    ]

LIST_ACTTYPE = [
        ('MI0001', "Manutenzione Interna"),
        ("MEX001", "Manutenzione Esterna"),
    ]

class qualifiche(models.Model):
    qualifica = models.CharField(_("Qualifica"), max_length=255, choices=TIPO_QUALIFICHE)
    codiceSAP = models.CharField(_("Codice SAP"), max_length=255)

    class Meta:
        verbose_name = _("qualifica")
        verbose_name_plural = _("qualifiche")
        app_label = 'Registro'

    def __str__(self):
        return self.qualifica

    def get_absolute_url(self):
        return reverse("qualifiche_detail", kwargs={"pk": self.pk})

class ditte(models.Model):
    nome = models.CharField(_("Nome"), max_length=255)
    codice = models.CharField(_("Codice"), max_length=255)
    codiceSAP = models.CharField(_("Codice SAP"), max_length=255) 
    vendor = models.CharField(_("Vendor"), max_length=255)
    qualifica = models.ManyToManyField(qualifiche, verbose_name=_("Qualifiche"))
    actType = models.CharField(_("ME/MI"), max_length=255, default="ME0001", choices=LIST_ACTTYPE)
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING, verbose_name=_("User"), null=True)

    class Meta:
        verbose_name = _("ditta")
        verbose_name_plural = _("ditte")
        app_label = 'Registro'

    def __str__(self):
        return self.nome

    def get_absolute_url(self):
        return reverse("ditte_detail", kwargs={"pk": self.pk})


class operatori(models.Model):
    nome = models.CharField(_("Nome"), max_length=255)
    Cognome = models.CharField(_("Cognome"), max_length=255)
    codiceSAP = models.CharField(_("Codice SAP"), max_length=255)
    codice = models.CharField(_("Codice"), max_length=255) 
    ditta = models.ForeignKey(ditte, verbose_name=_("Ditta"), on_delete=models.DO_NOTHING)
    qualifica = models.ForeignKey(qualifiche, verbose_name=_("qualifica"), on_delete=models.DO_NOTHING)

    class Meta:
        verbose_name = _("operatore")
        verbose_name_plural = _("operatori")
        app_label = 'Registro'

    def __str__(self):
        return self.codice

    def get_absolute_url(self):
        return reverse("operatori_detail", kwargs={"pk": self.pk})
    
    def getFullName(self):
        return self.nome + " " + self.Cognome

class ordini(models.Model):
    numero = models.CharField(_("Numero Ordine"), max_length=50, blank=True, null=True)
    confirmation_ref = models.CharField(_("Numero Conferma"), max_length=50,unique=True)
    activity = models.CharField(_("Activity"), max_length=50)
    text = models.CharField(_("Short text"), max_length=255,blank=True, null=True)
    location = models.CharField(_("Functional Location"), max_length=255)
    description =models.CharField(_("Description"), max_length=255,blank=True, null=True)
    workcenter = models.CharField(_("Work Center"), max_length=50,blank=True, null=True)
    system = models.CharField(_("System Status"), max_length=50,blank=True, null=True)
    notification = models.CharField(_("Notification"), max_length=50)
    priority = models.CharField(_("Priority"), max_length=50)
    referencedate = models.CharField(_("Reference Date"), max_length=50,blank=True, null=True)
    vendor = models.CharField(_("Vendor"), max_length=50,blank=True, null=True)
    work = models.CharField(_("Work"), max_length=50,blank=True,null=True)
    actWork = models.CharField(_("Actual Work"), max_length=50,blank=True,null=True)
    
    class Meta:
        verbose_name = _("ordini")
        verbose_name_plural = _("ordinis")
        app_label = 'Registro'

    def __str__(self):
        return f"{self.numero}/{self.activity}"

    def get_absolute_url(self):
        return reverse("ordini_detail", kwargs={"pk": self.pk})
    
    objects = models.Manager()


class registrazioniTemp(models.Model):
    workorder_ref = models.ForeignKey(ordini, verbose_name=_("Ordine"), on_delete=models.DO_NOTHING, null=True, blank=True)
    confirmation_ref = models.CharField(_("Numero Conferma"), max_length=50)
    operatore = models.ForeignKey(operatori, verbose_name=_("Operatore"), on_delete=models.DO_NOTHING)
    ore_ordinarie = models.FloatField(_("Ore Ordinarie"),default=0)
    ore_straordinarie = models.FloatField(_("Ore Straordinarie"),default=0)
    ore_festive = models.FloatField(_("Ore Festive"),default=0)
    ore_reperibili = models.CharField(_("Numero di Reperibilitá"),max_length=50, blank=True,null=True)
    data_inizio = models.DateTimeField(_("Data Inzio Lavori"), auto_now=False, auto_now_add=False)
    data_fine = models.DateTimeField(_("Data Fine lavori"), auto_now=False, auto_now_add=False)
    data_registrazione = models.DateTimeField(_("Data registrazione"), auto_now=False, auto_now_add=False)
    lavoro_concluso = models.BooleanField(_("Lavoro Concluso"))
    tipo_prestazione = models.CharField(_("Tipo Prestazione"), max_length=50, choices=TIPO_PRESTAZIONE, default="Economia")
    esportata = models.BooleanField(_("Esportata"), null=True, blank=True, default=False)
    data_esportazione = models.DateTimeField(_("Data Esportazione"), auto_now=False, auto_now_add=False,null=True, blank=True)

    class Meta:
        verbose_name = _("registrazioniTemp")
        verbose_name_plural = _("registrazioniTemp")
        app_label = 'Registro'

    def __str__(self):
        return self.operatore.nome

    def get_absolute_url(self):
        return reverse("RegistrazioniTemp_detail", kwargs={"pk": self.pk})

class registrazioni(models.Model):
    workorder_ref = models.ForeignKey(ordini, verbose_name=_("Ordine"), on_delete=models.DO_NOTHING, null=True, blank=True)
    confirmation_ref = models.CharField(_("Numero Conferma"), max_length=50)
    operatore = models.ForeignKey(operatori, verbose_name=_("Operatore"), on_delete=models.DO_NOTHING)
    ore_ordinarie = models.FloatField(_("Ore Ordinarie"),default=0)
    ore_straordinarie = models.FloatField(_("Ore Straordinarie"),default=0)
    ore_festive = models.FloatField(_("Ore Festive"),default=0)
    ore_reperibili = models.CharField(_("Numero di Reperibilitá"),max_length=50, blank=True,null=True)
    data_inizio = models.DateTimeField(_("Data Inzio Lavori"), auto_now=False, auto_now_add=False)
    data_fine = models.DateTimeField(_("Data Fine lavori"), auto_now=False, auto_now_add=False)
    data_registrazione = models.DateTimeField(_("Data registrazione"), auto_now=False, auto_now_add=False)
    lavoro_concluso = models.BooleanField(_("Lavoro Concluso"))
    tipo_prestazione = models.CharField(_("Tipo Prestazione"), max_length=50, choices=TIPO_PRESTAZIONE, default="Economia")
    esportata = models.BooleanField(_("Esportata"), null=True, blank=True, default=False)
    data_esportazione = models.DateTimeField(_("Data Esportazione"), auto_now=False, auto_now_add=False,null=True, blank=True)

    class Meta:
        verbose_name = _("Registrazione")
        verbose_name_plural = _("Registrazioni")
        app_label = 'Registro'

    def __str__(self):
        return self.operatore.nome

    def get_absolute_url(self):
        return reverse("Registrazioni_detail", kwargs={"pk": self.pk})
    
    def getSAP(self):
        obj = False
        try:
            obj = ordini.objects.get(confirmation_ref = self.confirmation_ref)
        except ordini.DoesNotExist:
            pass    
        if not self.workorder_ref and obj:
            self.workorder_ref = obj

        if self.workorder_ref:
            return {"Confirmation": self.confirmation_ref, 
                    "Order": self.workorder_ref.numero, 
                    "Activity": self.workorder_ref.activity,
                    "SubOp":"",
                    "CapacityCategory":"",
                    "Split":"",
                    "ActWork": self.ore_ordinarie+self.ore_festive+self.ore_straordinarie, 
                    "Stat": self.data_inizio.date().strftime("%d.%m.%Y"), 
                    "StartTime": self.data_inizio.time().strftime("%H:%M:%S"), 
                    "End": self.data_fine.date().strftime("%d.%m.%Y"), 
                    "EndTime": self.data_fine.time().strftime("%H:%M:%S"),
                    "Pers": "",
                    "Plnt": "",
                    "PostingDate": self.data_registrazione.date().strftime("%d.%m.%Y"), 
                    "ActType": getActType(self.tipo_prestazione), # self.operatore.ditta.actType, 
                    "WorkCenter": self.operatore.ditta.codiceSAP,
                    "Rem": self.lavoro_concluso,
                    "Alnd": "",
                    "WgeTy": "",
                    "Unit": "",
                    "OprShortText": self.workorder_ref.text,
                    "Suboperation": "",
                    "Capacity": "",
                    "SplitNumber": "",
                    "Reper": self.ore_reperibili}
        else:
            return {"Confirmation": self.confirmation_ref, 
                    "Order": "", 
                    "Activity": "",
                    "SubOp":"",
                    "CapacityCategory":"",
                    "Split":"",
                    "ActWork": self.ore_ordinarie+self.ore_festive+self.ore_straordinarie, 
                    "Stat": self.data_inizio.date().strftime("%d.%m.%Y"), 
                    "StartTime": self.data_inizio.time().strftime("%H:%M:%S"), 
                    "End": self.data_fine.date().strftime("%d.%m.%Y"), 
                    "EndTime": self.data_fine.time().strftime("%H:%M:%S"),
                    "Pers. No.": "",
                    "Plnt": "",
                    "PostingDate": self.data_registrazione.date().strftime("%d.%m.%Y"), 
                    "ActType": getActType(self.tipo_prestazione), # self.operatore.ditta.actType, 
                    "WorkCenter": self.operatore.ditta.codiceSAP,
                    "Rem. Work": "",
                    "Alnd": "",
                    "WgeTy.": "",
                    "Unit": "",
                    "OprShortText": "",
                    "Suboperation": "",
                    "Capacity": "",
                    "SplitNumber": "" ,
                    "Reper": self.ore_reperibili
                    }
    

def getActType(tipo_prestazione):
    if tipo_prestazione == 'EC':
        return "MEX001"
    else:
        return "MEX002"