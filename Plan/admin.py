from django.contrib import admin
from django.contrib.auth.models import User, Group
from .models import *

from import_export import resources
from import_export.admin import ExportMixin
from import_export.admin import ImportExportModelAdmin

@admin.register(WorkOrder)
class WorkorderAdmin(ImportExportModelAdmin):
    list_display = ["name", "status", "type", "date_open", "date_close"]
    date_hierarchy = "date_open"
    list_filter = ["status","date_open"]
    ordering = ["status","date_open"]

@admin.register(WorkOrderSchedule)
class WorkorderScheduleAdmin(ImportExportModelAdmin):
    list_display = ["name", "description", "type", "scheduler" ]


@admin.register(Annunci)
class AnnunciAdmin(ImportExportModelAdmin):
    list_display = ["description", "date", "active", "permanente", "activatedAt" ]
    readonly_fields = ["activatedAt"]


@admin.register(Asset)
class AssetAdmin(ImportExportModelAdmin):
    list_display = ["name", "code", "description", "location" ]

@admin.register(Item)
class ItemAdmin(ImportExportModelAdmin):
    list_display = ["name", "coding", "description", "location", "type" ]

@admin.register(Resource)
class ResourceAdmin(ImportExportModelAdmin):
    list_display = ["name", "lastname", "position", "code", "active"]

@admin.register(Coding)
class CodingAdmin(ImportExportModelAdmin):
    list_display = ["internalCode", "manufacturerCode", "supplierCode", "customerCode"]

@admin.register(Location)
class LocationAdmin(ImportExportModelAdmin):
    list_display = ["area", "site", "path", "parentPath"]

@admin.register(Scheduler)
class SchedulerAdmin(ImportExportModelAdmin):
    list_display = ["name", "frequency", "cyclic", "event", "dateStart", "dateEnd"]

@admin.register(Site)
class SiteAdmin(ImportExportModelAdmin):
    list_display = ["name", "code", "description", "address"]

@admin.register(Task)
class TaskAdmin(ImportExportModelAdmin):
    list_display = ["name", "description", "type"]

@admin.register(WorkIstruction)
class WorkIstructionAdmin(ImportExportModelAdmin):
    list_display = ["name"]

@admin.register(locPath)
class locPathAdmin(ImportExportModelAdmin):
    list_display = ["code"]

@admin.register(AllocazionePersonale)
class AllocazionePersonaleAdmin(ImportExportModelAdmin):
    list_display = ["location", 'get_resources']
    
    def get_resources(self, obj):
        return "\n".join([f"[{p.name}{p.lastname}]" for p in obj.resources.all()])
    
class UserResource(resources.ModelResource):
    class Meta:
        model = User
        fields = ('id','username','first_name', 'last_name', 'email')

