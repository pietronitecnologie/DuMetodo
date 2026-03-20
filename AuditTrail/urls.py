from django.urls import path
from . import views

urlpatterns = [
    path('', views.audit_log_list, name='audit_log_list'),
    path('object/<int:content_type_id>/<int:object_id>/', views.audit_log_for_object, name='audit_log_for_object'),
    path('ordine/<int:ordine_id>/', views.ordine_audit_log, name='ordine_audit_log'),
    path('linea/<int:linea_id>/', views.linea_audit_log, name='linea_audit_log'),
]
