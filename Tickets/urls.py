from django.urls import path

from . import views


urlpatterns = [
    path("", views.ticket_list, name="ticket_list"),
    path("mese/", views.ticket_month, name="ticket_month"),
    path("export/", views.ticket_export_list, name="ticket_export_list"),
    path("nuovo/", views.ticket_create, name="ticket_create"),
    path("nuovo-da-commessa/", views.ticket_create_from_order, name="ticket_create_from_order"),
    path("fetch/", views.ticket_fetch_now, name="ticket_fetch_now"),
    path("bar/", views.ticket_bar, name="ticket_bar"),
    path("<int:pk>/", views.ticket_detail, name="ticket_detail"),
    path("<int:pk>/export/", views.ticket_export_detail, name="ticket_export_detail"),
    path("<int:pk>/reply/", views.ticket_reply, name="ticket_reply"),
    path("<int:pk>/stato/<str:new_state>/", views.ticket_change_state, name="ticket_change_state"),
    path("<int:pk>/chiudi-da-commessa/", views.ticket_close_from_order, name="ticket_close_from_order"),
    path("<int:pk>/ordine/", views.ticket_link_ordine, name="ticket_link_ordine"),
    path("<int:pk>/elimina/", views.ticket_delete, name="ticket_delete"),
]
