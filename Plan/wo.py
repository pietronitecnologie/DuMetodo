from .models import WorkOrder, Resource, WorkOrderSchedule
from django.db.models import Q
from datetime import datetime, timedelta
import pytz

tz = pytz.timezone('Europe/Rome')
utc = pytz.UTC

#Check if schedule is passed.
def checkSchedule(date, frequency):
    try:
        if datetime.today().replace(tzinfo=tz) >= (date+ timedelta(days=frequency)).replace(tzinfo=tz):
            return True
        else:
            return False
    except:
        return False

def createPM():
    print("DEBUG: Update PM")
    woNotCLose = WorkOrder.objects.filter(~Q(status = "CL"))
    woslist = WorkOrderSchedule.objects.all()

    woNames = set(wo.name for wo in woNotCLose)
    print("WO Names: ",woNames)

    for wos in woslist:
        #if there is a workorder open with the same name -> pass
        if wos.name in woNames:
            print("WO Schedule already exists:", wos.name)
            pass
        elif wos not in woNames:
            print ("WO Schedule not exists, Checking Work Order:", wos.name)
            #Last closed wo
            ws = WorkOrder.objects.filter(status = "CL").filter(name = wos.name).order_by('-date_close')
            createWoItem = False
            #WO already exist and close but time to create a new one.
            if ws.count() > 0:
                wo = ws.first()    
                try:       
                    createWoItem = checkSchedule(wo.date_close,wos.scheduler.frequency)
                except:
                    createWoItem = False
            #WO never created.
            else:
                createWoItem = True
            
            #create WO
            if createWoItem:
                print ("Creating Work Order:", wos.name)
                won = WorkOrder(name = wos.name,      
                            description = wos.description,        
                            status = wos.status,        
                            type = wos.type)
                won.save()
                for i in wos.asset.all():
                    won.asset.add(i)
                for i in wos.wi.all():
                    won.wi.add(i)
                for i in wos.parts.all():
                    won.parts.add(i)
                for i in wos.tools.all():
                    won.tools.add(i) 
                for i in wos.resources.all():
                    won.resources.add(i) 
                
            else:
                pass

    return True

