from calendar import month
import datetime
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.models import User

# Create your models here.
LIST_POSITIONS =[
    ("LV", "Lavoratore"),
    ("LS", "Lavoratore Specilizzato"),
    ("AM", "Amministrazione"),
    ("QA", "Qualita")
]

LIST_TSK_TYPES =[
    ("IN", "Inspection"),
    ("AC", "Action"),
    ("CH", "Checks"),
    ("QA", "Qualita")
]


LIST_WO_TYPES =[
    ("MA", "Maintenance"),
    ("QA", "Qualita")
]

LIST_ITEMS =[
    ("TO", "Tool"),
    ("PA", "Part"),
]


LIST_STATUS =[
    ("OP", "Open"),
    ("CL", "Closed"),
    ("PL", "Planned"),
]

CSS_COLORS = [
    ("blue", "Blue"),
    ("lightblue", "Light Blue"),
    ("green", "Green"),
    ("lightgreen", "Light Green"),
    ("orange", "Orange"),
    ("lightcoral", "Light Orange"),
    ("yellow", "Yellow"),
    ("lightyellow", "Light Yellow"),
    ("pink", "Pink"),
    ("lightpink", "Light Pink"),
    ("purple", "Purple"),
    ("plum", "Light Purple"),
]

class Resource(models.Model):
    name = models.CharField(_("Name"), max_length=50)
    lastname = models.CharField(_("Last Name"), max_length=50)
    position = models.CharField(_("Position"), max_length=50, choices=LIST_POSITIONS)
    code = models.CharField(_("Code"), max_length=50, unique=True)
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING, verbose_name=_("User"), null=True)
    active = models.BooleanField(_("Resource Active"), default=True)
    color = models.CharField(_("Color"), max_length=20, choices=CSS_COLORS, default="blue")

    class Meta:
        verbose_name = _("Resource")
        verbose_name_plural = _("Resources")
        app_label = "Plan"

    def __str__(self):
        return f"{self.name} {self.lastname}" or ''

    def get_absolute_url(self):
        return reverse("Resource_detail", kwargs={"pk": self.pk})

    def sigle(self):
        return self.lastname+self.name[0]

class Coding(models.Model):
    manufacturerCode = models.CharField(_("Manufacturer Code"), max_length=50, blank=True)
    supplierCode = models.CharField(_("Supplier Code"), max_length=50, blank=True)
    internalCode = models.CharField(_("Internal Code"), max_length=50, unique=True)
    customerCode = models.CharField(_("Customer Code"), max_length=50, blank=True)
    rawMaterialCode = models.CharField(_("Raw Material Code"), max_length=50, blank=True)

    class Meta:
        verbose_name = _("coding")
        verbose_name_plural = _("codings")
        app_label = 'Plan'
        
    def __str__(self):
        return self.internalCode

    def get_absolute_url(self):
        return reverse("coding_detail", kwargs={"pk": self.pk})

class Site(models.Model):
    code = models.CharField(_("Code"), max_length=50, unique=True)
    name =  models.CharField(_("Name"), max_length=50)
    description = models.CharField(_("Description"), max_length=50)
    address = models.TextField(_("Address"))

    class Meta:
        verbose_name = _("Site")        
        verbose_name_plural = _("Sites ")
        app_label = 'Plan'

    def __str__(self):
        return self.name or ''

    def get_absolute_url(self):
        return reverse("Site_  detail", kwargs={"pk": self.pk})
    
class Scheduler(models.Model):
    name = models.CharField(_("Name"), max_length=50)
    dateStart = models.DateTimeField(_("Start Date"), auto_now=False, auto_now_add=False)
    dateEnd = models.DateTimeField(_("End Date"), auto_now=False, auto_now_add=False)
    cyclic = models.BooleanField(_("Cycle Scheduler"), default=True, blank=True, null=True)
    event = models.BooleanField(_("Event Scheduler"), default=True, blank=True, null=True)
    frequency = models.IntegerField(_("Repeat Every [Days]"))

    class Meta:
        verbose_name = _("Scheduler")
        verbose_name_plural = _("Schedulers")
        app_label = 'Plan'

    def __str__(self):
        return self.name or ''

    def get_absolute_url(self):
        return reverse("Scheduler_detail", kwargs={"pk": self.pk})
    
class Task(models.Model):
    name = models.CharField(_("Name"), max_length=50)
    description = models.TextField(_("Description"))
    type = models.CharField(_("Type"), max_length=50, choices=LIST_TSK_TYPES)

    class Meta:
        verbose_name = _("Task")
        verbose_name_plural = _("Tasks")
        app_label = 'Plan'

    def __str__(self):
        return self.name or ''

    def get_absolute_url(self):
        return reverse("Task_detail", kwargs={"pk": self.pk})

class WorkIstruction(models.Model):
    name = models.CharField(_("Name"), max_length=50)
    tasks = models.ManyToManyField(Task, verbose_name=_("Tasks"))
    

    class Meta:
        verbose_name = _("WorkIstruction")
        verbose_name_plural = _("WorkIstructions")
        app_label = 'Plan'

    def __str__(self):
        return self.name or ''

    def get_absolute_url(self):
        return reverse("WorkIstruction_detail", kwargs={"pk": self.pk})

class locPath(models.Model):
    code = models.CharField(_("Code"), max_length=50, unique=True)
    

    class Meta:
        verbose_name = _("locPath")
        verbose_name_plural = _("locPaths")
        app_label = 'Plan'

    def __str__(self):
        return self.code

    def get_absolute_url(self):
        return reverse("locPath_detail", kwargs={"pk": self.pk})

class Location(models.Model):
    site = models.ForeignKey(Site, verbose_name=_("Site"), on_delete=models.DO_NOTHING)
    area = models.CharField(_("Area"), max_length=50)
    path = models.ForeignKey(locPath, related_name="Path", verbose_name=_("Path"), on_delete=models.DO_NOTHING)
    parentPath = models.ForeignKey(locPath, related_name="Parent_Path", verbose_name=_("Parent Path"), on_delete=models.DO_NOTHING, null=True)
    class Meta:
        verbose_name = _("Location")
        verbose_name_plural = _("Locations")
        app_label = 'Plan'

    def __str__(self):
        return self.area or ''

    def get_absolute_url(self):
        return reverse("Location_detail", kwargs={"pk": self.pk})

class Asset(models.Model):
    code = models.CharField(_("Code"), max_length=50)
    name = models.CharField(_("Name"), max_length=50)
    description = models.CharField(_("Description"), max_length=50)    
    location = models.ForeignKey(Location, verbose_name=_("Location"), on_delete=models.DO_NOTHING)
    class Meta:
        verbose_name = _("Asset")
        verbose_name_plural = _("Assets")
        app_label = 'Plan'

    def __str__(self):
        return self.name or ''

    def get_absolute_url(self):
        return reverse("Asset_detail", kwargs={"pk": self.pk})

class Item(models.Model):
    name = models.CharField(_("Name"), max_length=50)
    coding = models.ForeignKey(Coding, verbose_name=_("Codiing"), on_delete=models.DO_NOTHING)
    description = models.TextField(_("Description"))
    location = models.ForeignKey(Location, verbose_name=_("Location"), on_delete=models.DO_NOTHING)
    type = models.CharField(_("Type"), max_length=50, choices=LIST_ITEMS)
    class Meta:
        verbose_name = _("Item")
        verbose_name_plural = _("Items")
        app_label = 'Plan'

    def __str__(self):
        return self.name or ''

    def get_absolute_url(self):
        return reverse("Item_detail", kwargs={"pk": self.pk})

class WorkOrder(models.Model):
    id = models.AutoField(_("ID"), primary_key=True)
    name = models.CharField(_("Name"), max_length=50)
    description = models.TextField(_("Description"))
    asset = models.ManyToManyField(Asset, verbose_name=_("Assets"))
    wi = models.ManyToManyField(WorkIstruction, verbose_name=_("Work Istructions"))
    parts = models.ManyToManyField(Item, related_name="PartsWO", verbose_name=_("Parts Used"), blank=True)
    tools = models.ManyToManyField(Item, related_name="ToolsWO", verbose_name=_("Tools to Use"), blank=True)
    resources = models.ManyToManyField(Resource, verbose_name=_("Resources"))    
    status = models.CharField(_("Status"), max_length=50, choices=LIST_STATUS, default="PL")
    type = models.CharField(_("Type"), max_length=50, choices=LIST_WO_TYPES, default="MA")
    date_created = models.DateTimeField(_("Creation Date"), auto_now=False, auto_now_add=True)
    date_modified = models.DateTimeField(_("Modified Date"), auto_now=True, auto_now_add=False)
    date_open = models.DateTimeField(_("Open Date"), auto_now=False, auto_now_add=False, blank=True, null=True)
    date_close = models.DateTimeField(_("Closure Date"), auto_now=False, auto_now_add=False, blank=True, null=True)
    date_due = models.DateTimeField(_("Due Date"), auto_now=False, auto_now_add=False, blank=True, null=True)

    class Meta:
        verbose_name = _("WorkOrder")
        verbose_name_plural = _("WorkOrders")
        app_label = 'Plan'

    def __str__(self):
        return self.name or ''

    def get_absolute_url(self):
        return reverse("WorkOrder_detail", kwargs={"pk": self.pk})

class WorkOrderSchedule(models.Model):
    id = models.AutoField(_("ID"), primary_key=True)
    name = models.CharField(_("Name"), max_length=50)
    description = models.TextField(_("Description"))
    asset = models.ManyToManyField(Asset, verbose_name=_("Assets"))
    wi = models.ManyToManyField(WorkIstruction, verbose_name=_("Work Istructions"))
    parts = models.ManyToManyField(Item, related_name="PartsWS", verbose_name=_("Parts Used"), blank=True)
    tools = models.ManyToManyField(Item, related_name="ToolsWS", verbose_name=_("Tools to Use"), blank=True)
    resources = models.ManyToManyField(Resource, verbose_name=_("Resources"))    
    status = models.CharField(_("Crate on Status"), max_length=50, choices=LIST_STATUS, default="PL")
    type = models.CharField(_("Type"), max_length=50, choices=LIST_WO_TYPES, default="MA")
    scheduler = models.ForeignKey(Scheduler, verbose_name=_("Scheduler"), on_delete=models.DO_NOTHING)
    
    class Meta:
        verbose_name = _("WorkOrder Schedule")
        verbose_name_plural = _("WorkOrders Schedule")
        app_label = 'Plan'

    def __str__(self):
        return self.name or ''

    def get_absolute_url(self):
        return reverse("WorkOrderSchedule_detail", kwargs={"pk": self.pk})
    
class Comments(models.Model):
    author = models.CharField(_("Author"), max_length=50)
    text = models.TextField(_("Comment"))
    date_comment = models.DateTimeField(_("Date"), auto_now=False, auto_now_add=True)
    wo_ref = models.ForeignKey(WorkOrder, verbose_name=_("Work Order"), on_delete=models.DO_NOTHING)
    

    class Meta:
        verbose_name = _("Comments")
        verbose_name_plural = _("Commentss")
        app_label="Plan"

    def __str__(self):
        return self.author

    def get_absolute_url(self):
        return reverse("Comments_detail", kwargs={"pk": self.pk})


class Annunci(models.Model):
    date = models.DateField(_("Data Annuncio"), auto_now=False, auto_now_add=False)
    description = models.TextField(_("Descrizione"))
    active = models.BooleanField(_("Attiva"))
    activatedAt = models.DateTimeField(_("Attivato il"), null=True, blank=True, editable=False)
    permanente = models.BooleanField(_("Non scade (sempre visibile finché attivo)"), default=False)

    def save(self, *args, **kwargs):
        if self.active and not self.activatedAt:
            self.activatedAt = timezone.now()
        if not self.active:
            self.activatedAt = None
        super().save(*args, **kwargs)

    @property
    def isExpired(self):
        if not self.active or not self.activatedAt or self.permanente:
            return False
        return timezone.now() >= self.activatedAt + datetime.timedelta(days=1)

class AllocazionePersonale(models.Model):
    resources = models.ManyToManyField("Plan.Resource", verbose_name=_("Risorse"), blank=True)
    location = models.ForeignKey("Plan.Location", verbose_name=_("Area"), on_delete=models.DO_NOTHING, unique=True)

    class Meta:
        verbose_name = _("AllocazionePersonale")
        verbose_name_plural = _("AllocazionePersonales")

    def __str__(self):
        return f"{self.location}"

    def get_absolute_url(self):
        return reverse("AllocazionePersonale_detail", kwargs={"pk": self.pk})
