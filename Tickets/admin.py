from django.contrib import admin
from .models import Ticket, TicketReply


class TicketReplyInline(admin.TabularInline):
    model = TicketReply
    extra = 0


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "titolo", "mittente", "stato", "data_inserimento", "data_chiusura", "ordine")
    list_filter = ("stato",)
    search_fields = ("titolo", "mittente", "oggetto_mail", "corpo")
    inlines = [TicketReplyInline]


@admin.register(TicketReply)
class TicketReplyAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket", "user", "from_email", "data", "is_email")
