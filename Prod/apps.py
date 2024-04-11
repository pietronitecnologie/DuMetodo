from django.apps import AppConfig


class ProdConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'Prod'

    def ready(self):
        from . import updater
        updater.scheduleShift()
        updater.scheduleReadEmail()
        updater.scheduleImportOrderByMail()
        updater.scheduleSyncOrders()

        
