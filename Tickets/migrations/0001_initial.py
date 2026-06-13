from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Ticket',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('titolo', models.CharField(max_length=255, verbose_name='Titolo')),
                ('corpo', models.TextField(blank=True, verbose_name='Corpo')),
                ('mittente', models.CharField(blank=True, max_length=255, verbose_name='Mittente')),
                ('destinatari', models.TextField(blank=True, verbose_name='Destinatari (To)')),
                ('cc', models.TextField(blank=True, verbose_name='CC')),
                ('oggetto_mail', models.CharField(blank=True, max_length=500, verbose_name='Oggetto Mail')),
                ('message_id', models.CharField(blank=True, max_length=500, null=True, unique=True, verbose_name='Message-ID')),
                ('stato', models.CharField(choices=[('INS', 'Inserito'), ('LAV', 'In Lavorazione'), ('CLO', 'Chiuso')], default='INS', max_length=10, verbose_name='Stato')),
                ('data_inserimento', models.DateTimeField(auto_now_add=True, verbose_name='Data Inserimento')),
                ('data_lavorazione', models.DateTimeField(blank=True, null=True, verbose_name='Inizio Lavorazione')),
                ('data_chiusura', models.DateTimeField(blank=True, null=True, verbose_name='Data Chiusura')),
                ('num_persone', models.PositiveIntegerField(blank=True, null=True, verbose_name='Numero Persone')),
                ('num_ore', models.DecimalField(blank=True, decimal_places=2, max_digits=6, null=True, verbose_name='Numero Ore')),
                ('ordine', models.CharField(blank=True, max_length=100, verbose_name='Ordine')),
                ('assigned_to', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='tickets_assigned', to=settings.AUTH_USER_MODEL, verbose_name='Assegnato a')),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='tickets_created', to=settings.AUTH_USER_MODEL, verbose_name='Creato da')),
            ],
            options={
                'verbose_name': 'Ticket',
                'verbose_name_plural': 'Ticket',
                'ordering': ['-data_inserimento'],
            },
        ),
        migrations.CreateModel(
            name='TicketReply',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('from_email', models.CharField(blank=True, max_length=255, verbose_name='From')),
                ('body', models.TextField(verbose_name='Messaggio')),
                ('data', models.DateTimeField(auto_now_add=True, verbose_name='Data')),
                ('is_email', models.BooleanField(default=False, verbose_name='Ricevuto via Email')),
                ('ticket', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='replies', to='Tickets.ticket', verbose_name='Ticket')),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name='Utente')),
            ],
            options={
                'ordering': ['data'],
            },
        ),
    ]
