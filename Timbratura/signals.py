from django.db.models.signals import post_save, pre_delete
from django.contrib.auth.models import User
from django.dispatch import receiver
from .models import Timbratura
from django.utils import timezone

# Signal to update date_end of the previous instance after saving the next instance
@receiver(post_save, sender=Timbratura)
def update_previous_date_end(sender, instance, **kwargs):
    previous_timbratura = Timbratura.objects.filter(date__lt=instance.date).filter(resource = instance.resource).order_by('-date').first()
    if previous_timbratura:
        if previous_timbratura.location.path.code != "GK01-OUT":
            duration = instance.date - previous_timbratura.date
            previous_timbratura.duration = duration
            previous_timbratura.save()
