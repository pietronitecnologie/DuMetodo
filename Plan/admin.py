from django.contrib import admin
from .models import *
from import_export.admin import ImportExportModelAdmin

@admin.register(WorkOrder)
class WorkorderAdmin(ImportExportModelAdmin):
    list_display = ["name", "status", "type", "date_open", "date_close"]
    date_hierarchy = "date_open"
    list_filter = ["status","date_open"]
    ordering = ["status","date_open"]

@admin.register(WorkOrderSchedule)
class WorkorderScheduleAdmin(admin.ModelAdmin):
    list_display = ["name", "description", "type", "scheduler" ]


@admin.register(Asset)
class AssetAdmin(ImportExportModelAdmin):
    list_display = ["name", "code", "description", "location" ]

@admin.register(Item)
class ItemAdmin(ImportExportModelAdmin):
    list_display = ["name", "coding", "description", "location", "type" ]

@admin.register(Resource)
class ResourceAdmin(ImportExportModelAdmin):
    list_display = ["name", "lastname", "position", "code"]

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

# Register your models here.
admin.site.register(WorkIstruction)
admin.site.register(locPath)
