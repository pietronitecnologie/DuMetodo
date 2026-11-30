from django.apps import AppConfig


class RegistroConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "metodo.registro"
    verbose_name = "Registro delle attività"

    def ready(self) -> None:
        from . import lavori

        lavori.collega_segnali()
