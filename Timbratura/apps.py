from django.apps import AppConfig


class TimbraturaConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'Timbratura'
    
    def ready(self):
        import  Timbratura.signals  # noqa