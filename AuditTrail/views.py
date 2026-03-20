from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from .models import AuditLog
from Prod.models import Ordine, Linea


@staff_member_required
def audit_log_list(request):
    """
    Vista per visualizzare tutti i log di audit.
    Accessibile solo agli staff members.
    Supporta filtri per tipo di oggetto e pagination.
    """
    # Ottieni il filtro selezionato
    filter_type = request.GET.get('filter', 'all')
    
    # Query base
    logs_query = AuditLog.objects.select_related('content_type', 'user').all()
    
    # Applica filtri
    if filter_type == 'ordine':
        content_type = ContentType.objects.get_for_model(Ordine)
        logs_query = logs_query.filter(content_type=content_type)
    elif filter_type == 'linea':
        content_type = ContentType.objects.get_for_model(Linea)
        logs_query = logs_query.filter(content_type=content_type)
    
    # Paginazione
    paginator = Paginator(logs_query, 25)  # 25 log per pagina
    page = request.GET.get('page', 1)
    
    try:
        logs = paginator.page(page)
    except PageNotAnInteger:
        logs = paginator.page(1)
    except EmptyPage:
        logs = paginator.page(paginator.num_pages)
    
    context = {
        'logs': logs,
        'title': 'Audit Logs',
        'filter_type': filter_type,
        'total_logs': paginator.count
    }
    return render(request, 'AuditTrail/audit_log_list.html', context)


@staff_member_required
def audit_log_for_object(request, content_type_id, object_id):
    """
    Vista per visualizzare i log di audit per un oggetto specifico.
    """
    content_type = ContentType.objects.get(id=content_type_id)
    logs_query = AuditLog.objects.filter(
        content_type=content_type,
        object_id=object_id
    ).select_related('user').order_by('-timestamp')
    
    # Paginazione
    paginator = Paginator(logs_query, 20)  # 20 log per pagina
    page = request.GET.get('page', 1)
    
    try:
        logs = paginator.page(page)
    except PageNotAnInteger:
        logs = paginator.page(1)
    except EmptyPage:
        logs = paginator.page(paginator.num_pages)
    
    context = {
        'logs': logs,
        'content_type': content_type,
        'object_id': object_id,
        'title': f'Audit Logs per {content_type.model} #{object_id}'
    }
    return render(request, 'AuditTrail/audit_log_detail.html', context)


@staff_member_required
def ordine_audit_log(request, ordine_id):
    """
    Vista specifica per visualizzare i log di un Ordine.
    """
    content_type = ContentType.objects.get_for_model(Ordine)
    logs_query = AuditLog.objects.filter(
        content_type=content_type,
        object_id=ordine_id
    ).select_related('user').order_by('-timestamp')
    
    try:
        ordine = Ordine.objects.get(pk=ordine_id)
        ordine_repr = str(ordine)
    except Ordine.DoesNotExist:
        ordine_repr = f"Ordine #{ordine_id} (Eliminato)"
    
    # Paginazione
    paginator = Paginator(logs_query, 20)  # 20 log per pagina
    page = request.GET.get('page', 1)
    
    try:
        logs = paginator.page(page)
    except PageNotAnInteger:
        logs = paginator.page(1)
    except EmptyPage:
        logs = paginator.page(paginator.num_pages)
    
    context = {
        'logs': logs,
        'object_repr': ordine_repr,
        'title': f'Audit Logs per Ordine: {ordine_repr}'
    }
    return render(request, 'AuditTrail/audit_log_detail.html', context)


@staff_member_required
def linea_audit_log(request, linea_id):
    """
    Vista specifica per visualizzare i log di una Linea.
    """
    content_type = ContentType.objects.get_for_model(Linea)
    logs_query = AuditLog.objects.filter(
        content_type=content_type,
        object_id=linea_id
    ).select_related('user').order_by('-timestamp')
    
    try:
        linea = Linea.objects.get(pk=linea_id)
        linea_repr = str(linea)
    except Linea.DoesNotExist:
        linea_repr = f"Linea #{linea_id} (Eliminata)"
    
    # Paginazione
    paginator = Paginator(logs_query, 20)  # 20 log per pagina
    page = request.GET.get('page', 1)
    
    try:
        logs = paginator.page(page)
    except PageNotAnInteger:
        logs = paginator.page(1)
    except EmptyPage:
        logs = paginator.page(paginator.num_pages)
    
    context = {
        'logs': logs,
        'object_repr': linea_repr,
        'title': f'Audit Logs per Linea: {linea_repr}'
    }
    return render(request, 'AuditTrail/audit_log_detail.html', context)

