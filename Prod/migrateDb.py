from django.shortcuts import render, redirect
''' 
+---------------+--------------+------+-----+---------+----------------+
| Field         | Type         | Null | Key | Default | Extra          |
+---------------+--------------+------+-----+---------+----------------+
| id            | double       | NO   | PRI | NULL    | auto_increment |
| Per_rif       | varchar(10)  | YES  | MUL | NULL    |                |
| Ser_num       | varchar(15)  | YES  |     | NULL    |                |
| Ord_num       | varchar(15)  | NO   | MUL | NULL    |                |
| Appendice     | varchar(15)  | YES  |     | NULL    |                |
| Row_num       | int(11)      | NO   |     | NULL    |                |
| Reg_date      | date         | NO   |     | NULL    |                |
| Cons_date     | date         | YES  | MUL | NULL    |                |
| Cod_art       | varchar(50)  | NO   |     | NULL    |                |
| Variante      | varchar(15)  | YES  |     | NULL    |                |
| Quant         | double       | NO   |     | NULL    |                |
| Prezzo        | varchar(10)  | YES  |     | NULL    |                |
| Sc_1          | varchar(10)  | YES  |     | NULL    |                |
| Sc_2          | varchar(10)  | YES  |     | NULL    |                |
| Sc_3          | varchar(10)  | YES  |     | NULL    |                |
| Sc_4          | varchar(10)  | YES  |     | NULL    |                |
| Sc_5          | varchar(10)  | YES  |     | NULL    |                |
| Sc_uni        | varchar(10)  | YES  |     | NULL    |                |
| Prezzo_fin    | varchar(10)  | YES  |     | NULL    |                |
| Arr_date      | varchar(12)  | NO   |     | NULL    |                |
| Status        | varchar(15)  | NO   |     | NULL    |                |
| cons_geko     | varchar(10)  | YES  |     | NULL    |                |
| note          | varchar(500) | YES  |     | NULL    |                |
| autnote       | varchar(40)  | YES  |     | NULL    |                |
| notedmg       | varchar(300) | YES  |     | NULL    |                |
| autdmg        | varchar(40)  | YES  |     | NULL    |                |
| rif_magazzino | varchar(5)   | YES  |     | NULL    |                |
| rif_serie     | varchar(10)  | YES  |     | NULL    |                |
| cliente       | varchar(10)  | YES  |     | NULL    |                |
| manca         | int(11)      | NO   |     | 0       |                |
| scorta        | int(11)      | NO   |     | 0       |                |
| cl            | int(11)      | NO   |     | 0       |                |
+---------------+--------------+------+-----+---------+----------------+
'''
import datetime
from .models import Configuration, Ordine, ExtraFields, Linea
import mysql.connector

def migrateFromGeko():
    stop = False

    fDate, created = Configuration.objects.get_or_create(chiave = "DATA_MIGRAZIONE_FROM")
    if created:
        fDate.valore = (datetime.datetime.today() - datetime.timedelta(days=365)).strftime("%m/%d/%Y, %H:%M:%S")
        fDate.save()
        fromDate = fDate.valore 
    else:
        if datetime.datetime.strptime(fDate.valore, "%m/%d/%Y, %H:%M:%S") <= datetime.datetime.today():
            fromDate = (datetime.datetime.strptime(fDate.valore, "%m/%d/%Y, %H:%M:%S") + datetime.timedelta(days=2)).strftime("%m/%d/%Y, %H:%M:%S")
        else:
            stop = True

    tDate, created = Configuration.objects.get_or_create(chiave = "DATA_MIGRAZIONE_TO")
    if created:
        tDate.valore = (datetime.datetime.today() - datetime.timedelta(days=360)).strftime("%m/%d/%Y, %H:%M:%S")
        tDate.save()
        toDate = tDate.valore
    else:
        if datetime.datetime.strptime(tDate.valore, "%m/%d/%Y, %H:%M:%S") <= datetime.datetime.today():
            toDate = (datetime.datetime.strptime(tDate.valore, "%m/%d/%Y, %H:%M:%S") + datetime.timedelta(days=2)).strftime("%m/%d/%Y, %H:%M:%S")
        else:
            stop = True


    if not stop:
        dataBase = mysql.connector.connect(
            host ="gekosas.it",
            user ="gekosas_RoccoMySql",
            passwd ="NelMezzoDelCammin"
        )
    
        cursorObject = dataBase.cursor()
    
        qry = "select * from gekosas_1102815production.inc_ord where Reg_date between '"+fromDate+"' and '"+toDate+"';"
        cursorObject.execute(qry)
        
        rows = cursorObject.fetchall()

        print(rows)
        #id           = rows[0]
        #Per_rif      = rows[0]
        #Ser_num      = rows[0]
        #Ord_num      = rows[0]
        #Appendice    = rows[0]
        #Row_num      = rows[0]
        #Reg_date     = rows[0]
        #Cons_date    = rows[0]
        #Cod_art      = rows[0]
        #Variante     = rows[0]
        #Quant        = rows[0]
        #Prezzo       = rows[0]
        #Sc_1         = rows[0]
        #Sc_2         = rows[0]
        #Sc_3         = rows[0]
        #Sc_4         = rows[0]
        #Sc_5         = rows[0]
        #Sc_uni       = rows[0]
        #Prezzo_fin   = rows[0]
        #Arr_date     = rows[0]
        #Status       = rows[0]
        #cons_geko    = rows[0]
        #note         = rows[0]
        #autnote      = rows[0]
        #notedmg      = rows[0]
        #autdmg       = rows[0]
        #rif_magazzino= rows[0]
        #rif_serie    = rows[0]
        #cliente      = rows[0]
        #manca        = rows[0]
        #scorta       = rows[0]
        #cl           = rows[0]

        dataBase.close()



        #fDate = Configuration.objects.get(chiave = "DATA_MIGRAZIONE_FROM")
        #fDate.valore = fromDate
        #fDate.save()

        #tDate = Configuration.objects.get(chiave = "DATA_MIGRAZIONE_TO")
        #tDate.valore = toDate
        #tDate.save()
    
    return rows


def migrateRequest(request):
    rows = migrateFromGeko()
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Ordini',
        'action': 'migration',
        'debug': rows,
    }

    return render(request, template_name='tplDebug.html', context=context)