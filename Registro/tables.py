import django_tables2 as tables
from django.db import models
from django_filters import FilterSet, CharFilter, DateTimeFilter, ModelChoiceFilter
from django.forms import ModelForm, widgets
from django import forms
from .models import registrazioniTemp, registrazioni, operatori, ditte, ordini
from django_tables2.export.views import ExportMixin
from django.contrib.admin.widgets import FilteredSelectMultiple

class ListTextWidget(forms.TextInput):
    def __init__(self, data_list, name, *args, **kwargs):
        super(ListTextWidget, self).__init__(*args, **kwargs)
        self._name = name
        self._list = data_list
        self.attrs.update({'list':'list__%s' % self._name})

    def render(self, name, value, attrs=None, renderer=None):
        text_html = super(ListTextWidget, self).render(name, value, attrs=attrs)
        data_list = '<datalist id="list__%s">' % self._name
        for item in self._list:
            data_list += '<option value="%s">' % item
        data_list += '</datalist>'

        return (text_html + data_list)

class registrazioniTempTable(tables.Table):
    operatore = tables.Column(accessor = 'operatore.getFullName')
    class Meta:
        model = registrazioniTemp
        exclude = ("id", )
        attrs = {"class": "table table-striped small table-sm"}

class registrazioniTempFilter(FilterSet):
    class Meta:
        model = registrazioniTemp
        fields = {"operatore": ["exact"], "esportata": ["exact"]}

class registrazioniTempForm(ModelForm):
    operatore = forms.ModelChoiceField(queryset=operatori.objects.all(), widget=forms.TextInput, to_field_name="codice")
    workorder_ref = forms.ModelChoiceField(queryset=ordini.objects.all(), widget=ListTextWidget(data_list=ordini.objects.all(), name="workoder_ref"), to_field_name="numero", required=False)
    confirmation_ref = forms.CharField(widget=forms.TextInput(attrs={'readonly': 'readonly'}), required=False)

    class Meta:
        model = registrazioniTemp
        fields = '__all__'
        exclude = ["esportata", "data_esportazione"]
        widgets = {
            'operatore': widgets.Select(),
            'data_inizio': widgets.DateTimeInput(attrs={'type': 'datetime-local'}),
            'data_fine': widgets.DateTimeInput(attrs={'type': 'datetime-local'}),
            'data_registrazione': widgets.DateTimeInput(attrs={'type': 'datetime-local', 'readonly': 'readonly'}),
        }

class registrazioniTable(ExportMixin, tables.Table):
    export_formats = ["xls", "csv"]
    
    data_inizio = tables.DateTimeColumn(format="Y-m-d H:i:s")
    data_fine = tables.DateTimeColumn(format="Y-m-d H:i:s")
    data_registrazione = tables.DateTimeColumn(format="Y-m-d H:i:s")
    data_esportazione = tables.DateTimeColumn(format="Y-m-d H:i:s")

    class Meta:
        model = registrazioni
        exclude = ("id", )
        attrs = {"class": "table table-striped small table-sm"}
        fields = ("workorder_ref__numero",
                  "workorder_ref__activity",
                "confirmation_ref",
                "operatore__codice",
                "operatore__nome",
                "operatore__Cognome",
                "operatore__ditta__nome",
                "ore_ordinarie",
                "ore_straordinarie",
                "ore_festive",
                "ore_reperibili",
                "data_inizio",
                "data_fine",
                "data_registrazione",
                "lavoro_concluso",
                "tipo_prestazione",
                "esportata",
                "data_esportazione",)

    




class registrazioniFilter(FilterSet):
    operatore = ModelChoiceFilter(queryset=operatori.objects.all(),field_name="operatore", lookup_expr="exact", label="Operatore")
    ditta = ModelChoiceFilter(queryset=ditte.objects.all(),field_name="operatore__ditta", lookup_expr="exact", label="Ditte")
    data_inizio__gte = DateTimeFilter(field_name="data_inizio", lookup_expr="gte", widget=widgets.DateInput(attrs={'type': 'date'}), label="Data Inizio")
    data_fine__lte = DateTimeFilter(field_name="data_fine", lookup_expr="lte", widget=widgets.DateInput(attrs={'type': 'date'}), label="Data Fine")
    workorder = CharFilter(field_name="workorder_ref__numero", lookup_expr="contains", label="Numero Ordine")
    


class SAPTable(ExportMixin, tables.Table):
    Confirmation= tables.Column(verbose_name="Confirmation") 
    Order= tables.Column(verbose_name="Order")
    Activity= tables.Column(verbose_name="Activity")
    ActWork= tables.Column(verbose_name="Act.Work")
    Stat= tables.Column(verbose_name="Start")
    StartTime= tables.Column(verbose_name="Start time")
    End= tables.Column(verbose_name="End")
    EndTime= tables.Column(verbose_name="End time")
    Pers = tables.Column(verbose_name="Pers. No.")
    Plnt = tables.Column(verbose_name="Plnt")
    PostingDate= tables.Column(verbose_name="Posting date")
    ActType= tables.Column(verbose_name="Act.Type")
    WorkCenter= tables.Column(verbose_name="Work Center")
    Rem = tables.Column(verbose_name="Finale")
    Alnd = tables.Column(verbose_name="Alnd")
    WgeTy = tables.Column(verbose_name="WgeTy.")
    Unit = tables.Column(verbose_name="Unit")
    OprShortText= tables.Column(verbose_name="Opr.short text")
    Suboperation = tables.Column(verbose_name="Suboperation")
    Capacity = tables.Column(verbose_name="Capacity")
    SplitNumber = tables.Column(verbose_name="SplitNumber")
    Reper = tables.Column(verbose_name="Numero Reperibilità")
    class Meta:
        attrs = {"class": "table table-striped small table-sm"}

class SAPFilter(FilterSet):
    data_inizio__gte = DateTimeFilter(field_name="data_inizio", lookup_expr="gte", widget=widgets.DateInput(attrs={'type': 'date'}))
    data_fine__lte = DateTimeFilter(field_name="data_fine", lookup_expr="lte", widget=widgets.DateInput(attrs={'type': 'date'}))
    
    class Meta:
        fields = {"operatore": ["exact"], "esportata": ["exact"], "workorder_ref__numero":["contains"]}
    
class SAPTableGroup(ExportMixin, tables.Table):
    operatore__ditta__nome= tables.Column(verbose_name="Ditta") 
    data_registrazione__date= tables.Column(verbose_name="Data")
    ore= tables.Column(verbose_name="Ore")
    operatore__ditta__codiceSAP = tables.Column(verbose_name="WorkCenter")
    persone = tables.Column(verbose_name="Righe")
    class Meta:
        attrs = {"class": "table table-striped small table-sm"}

class SAPControlloGroup(ExportMixin, tables.Table):
    operatore__ditta__nome= tables.Column(verbose_name="Ditta") 
    operatore__nome= tables.Column(verbose_name="Nome") 
    operatore__Cognome= tables.Column(verbose_name="Cognome") 
    operatore__codice=tables.Column(verbose_name="Codice") 
    data_inizio= tables.DateTimeColumn(format ='d.m.Y')
    ore= tables.Column(verbose_name="Ore")
    ore_straordinarie= tables.Column(verbose_name="Ore Straordinarie")
    ore_festive= tables.Column(verbose_name="Ore Festive")
    class Meta:
        attrs = {"class": "table table-striped small table-sm"}


class SAPErrorTable(ExportMixin, tables.Table):
    Confirmation= tables.Column(verbose_name="Confirmation") 
    Order= tables.Column(verbose_name="Order")
    Activity= tables.Column(verbose_name="Activity")
    ActWork= tables.Column(verbose_name="Act.Work")
    Stat= tables.Column(verbose_name="Start")
    StartTime= tables.Column(verbose_name="Start time")
    End= tables.Column(verbose_name="End")
    EndTime= tables.Column(verbose_name="End time")
    Pers = tables.Column(verbose_name="Pers. No.")
    Plnt = tables.Column(verbose_name="Plnt")
    PostingDate= tables.Column(verbose_name="Posting date")
    ActType= tables.Column(verbose_name="Act.Type")
    WorkCenter= tables.Column(verbose_name="Work Center")
    Rem = tables.Column(verbose_name="Finale")
    Alnd = tables.Column(verbose_name="Alnd")
    WgeTy = tables.Column(verbose_name="WgeTy.")
    Unit = tables.Column(verbose_name="Unit")
    OprShortText= tables.Column(verbose_name="Opr.short text")
    Suboperation = tables.Column(verbose_name="Suboperation")
    Capacity = tables.Column(verbose_name="Capacity")
    SplitNumber = tables.Column(verbose_name="SplitNumber")
    Reper = tables.Column(verbose_name="Numero Reperibilità")
    class Meta:
        attrs = {"class": "table table-striped small table-sm",
                'tbody': {
                    'class': 'bg-danger',
                },
                'td':{
                    'class':'text-white'
                }
                }
        
