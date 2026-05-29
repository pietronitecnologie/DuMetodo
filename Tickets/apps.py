import os
import sys

from django.apps import AppConfig


class TicketsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'Tickets'
    verbose_name = 'Tickets'

    def ready(self):
        argv = " ".join(sys.argv).lower()
        skip_cmds = (
            "makemigrations", "migrate", "collectstatic", "shell",
            "createsuperuser", "test", "loaddata", "dumpdata",
            "showmigrations", "sqlmigrate", "check",
        )
        if any(c in argv for c in skip_cmds):
            return

        # runserver (autoreload) chiama ready() 2 volte: parti solo nel figlio
        if "runserver" in argv and os.environ.get("RUN_MAIN") != "true":
            return

        from . import updater
        updater.StartScheduler()
