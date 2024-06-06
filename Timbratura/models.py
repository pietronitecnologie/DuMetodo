from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from Plan.models import Resource, Location

class Timbratura(models.Model):
    resource = models.ForeignKey(Resource, verbose_name=_("Resources"), on_delete=models.DO_NOTHING)
    location = models.ForeignKey(Location, verbose_name=_("Location"), on_delete=models.DO_NOTHING)
    date_created = models.DateTimeField(_("Date Created"), auto_now=False, auto_now_add=True)
    date = models.DateTimeField(_("Date"), auto_now=False, auto_now_add=False, null=True)
    duration = models.DurationField(_("Duration"),null=True, blank=True)

    class Meta:
        verbose_name = _("timbratura")
        verbose_name_plural = _("timbraturas")
        app_label = "Timbratura"

    def __str__(self):
        return self.resource.name + " " + self.resource.lastname

    def get_absolute_url(self):
        return reverse("timbratura_detail", kwargs={"pk": self.pk})


