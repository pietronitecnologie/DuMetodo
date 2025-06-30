from django.shortcuts import render, redirect
from .models import Annunci, WorkOrder, Resource, WorkOrderSchedule, Asset, Location, Comments
import xlsxwriter
from django.http import HttpResponse
import datetime
from .wo import createPM
from django.contrib.auth.decorators import login_required, user_passes_test
from Prod.models import WorkOrderTraccia
from Reports.dashboard import NumeroArticoliConsegnati, NumeroOrdiniConsegnati

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

@user_passes_test(isGeko)
@login_required
def index(request):
    wo = WorkOrder.objects.all()
    wocl = WorkOrder.objects.filter(status = "CL")
    wopl = WorkOrder.objects.filter(status = "PL")
    woop = WorkOrder.objects.filter(status = "OP")
    
    compl = wocl.count() / wo.count()
    
    wot = WorkOrderTraccia.objects.filter(stato = "OPN")
    if len(wot) == 0:
        wot = False
    try:
        annunci = Annunci.objects.filter(active = True)
    except:
        annunci = []

    tplStats = {}
    now = datetime.datetime.now()
    dtF = datetime.datetime(now.year, now.month, 1)
    if now.month == 12:
        dtT = datetime.datetime(now.year + 1, 1, 1) - datetime.timedelta(days=1)
    else:
        dtT = datetime.datetime(now.year, now.month + 1, 1) - datetime.timedelta(days=1)

    tplStats['noArt']=NumeroArticoliConsegnati(dtF, dtT)
    tplStats['noOrd']=NumeroOrdiniConsegnati(dtF, dtT) 

    last_month = now - datetime.timedelta(days=30)
    dtF_last = datetime.datetime(last_month.year, last_month.month, 1)
    if last_month.month == 12:
        dtT_last = datetime.datetime(last_month.year + 1, 1, 1) - datetime.timedelta(days=1)
    else:
        dtT_last = datetime.datetime(last_month.year, last_month.month + 1, 1) - datetime.timedelta(days=1)

    lastStats = {}
    lastStats['noArt'] = NumeroArticoliConsegnati(dtF_last, dtT_last)
    lastStats['noOrd'] = NumeroOrdiniConsegnati(dtF_last, dtT_last)

    context = {
        "site": "Metodo",
        "app": "PLAN",
        "wo": wo,
        "wocl": wocl,
        "woop": woop,
        "wopl": wopl,
        "compl": compl,
        "wot": wot,
        "annunci":annunci,
        "tplStats":tplStats,
        "lastStats": lastStats,
        'current_month': now.strftime("%B %Y"),
        'last_month': (now - datetime.timedelta(days=30)).strftime("%B %Y"),
    }

    if request.GET.get("mode") == "clean":
        return render(request, 'Plan/dashboard/uixDashboard.html', context)    
    if request.GET.get("mode") == "annunci":
        return render(request, 'Plan/dashboard/uixAnnunci.html', context)   

    return render(request, "Plan/index.html", context)

@user_passes_test(isGeko)
@login_required
def woList(request):
    
    context = {
        "site": "Metodo",
        "app": "PLAN",
    }
    return render(request, "Plan/wo/list.html", context)

@user_passes_test(isGeko)
@login_required
def woSchedule(request):
    woQry = WorkOrderSchedule.objects.all()
    context = {
            "site": "Metodo",
            "app": "PLAN",
            "woQry":woQry,
        }
    return render(request, "Plan/wo/schedule.html", context)
    
@user_passes_test(isGeko)
@login_required
def tables(request):
    if request.GET.get("table") == "wo":
        show = request.GET.get("qry")
        if show == "all":
            qry = WorkOrder.objects.all()
        elif show == "list":
            qry = WorkOrder.objects.all()
        else:
            qry = []
            
        context = {
            "woQry":qry,
            "show": show
        }
        return render(request, "Plan/wo/woTable.html", context)

@user_passes_test(isGeko)
@login_required 
def modal(request):
    #/PLAN/modal?modal=wo&id={{q.id}}
    if request.GET.get("modal") == "wo":
        id = request.GET.get("id")
        print(id)
        qry = WorkOrder.objects.get(id = id)
        cmts = Comments.objects.filter(wo_ref = qry)
        context = {
            "woQry":qry,
            "cmts": cmts,
        }
        return render(request, "Plan/wo/woModal.html", context)
    
    #/PLAN/modal?modal=tk&taskId={{w.id}}&what=resources
    if request.GET.get("modal") == "tk":
        what = request.GET.get("what")
        if what == "resources":
            id = request.GET.get("taskId")
            task = WorkOrder.objects.filter(id = id)
            resources = Resource.objects.all()
            context = {
            "task":task[0],
            "resources":resources,
            }
            return render(request, "Plan/dashboard/handleResources.html", context)
        
    #/PLAN/modal?modal=tk&taskId={{w.id}}&what=wo
    if request.GET.get("modal") == "tk":
        what = request.GET.get("what")
        if what == "wo":
            id = request.GET.get("taskId")
            task = WorkOrder.objects.filter(id = id)
            context = {
            "task":task[0],
            }
            return render(request, "Plan/dashboard/handleWo.html", context)
        
    #/PLAN/modal?modal=ast&code={{a.code}}
    if request.GET.get("modal") == "ast":
        code = request.GET.get("code")
        ast = Asset.objects.get(code = code)
        wo = WorkOrder.objects.filter(asset = ast)
        context = {
        "ast":ast,
        "wo":wo,
        }
        return render(request, "Plan/asset/astModal.html", context)

@user_passes_test(isGeko)
@login_required
def tasksOperations(request):
    taskId = request.GET.get("taskId")
    action = request.GET.get("action")
    if action == "removeResource":
        id = request.GET.get("id")
        resource = Resource.objects.get(id = id)
        task = WorkOrder.objects.get(id = taskId)
        task.resources.remove(resource)
    
    if action == "addResource":
        id = request.GET.get("id")
        resource = Resource.objects.get(id = id)
        task = WorkOrder.objects.get(id = taskId)
        task.resources.add(resource)

    if action == "changeStatus":
        status = request.GET.get("status")
        task = WorkOrder.objects.get(id = taskId)
        task.status = status
        if status == 'OP':
            task.date_open = datetime.datetime.now()
        if status == 'CL':
            task.date_close = datetime.datetime.now()

        task.save()

    return redirect(index)

@user_passes_test(isGeko)
@login_required
def develop(request):
    ret = createPM()
    return redirect(index)

@user_passes_test(isGeko)
@login_required
def assetMain(request):
    ast = Asset.objects.all()


    context = {
        "site": "Metodo",
        "app": "PLAN",
        "ast": ast,
    }

    return render(request, "Plan/asset/assetMain.html", context)

