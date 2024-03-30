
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
from .models import Configuration
import mysql.connector

def migrateFromGeko():
    fDate, created = Configuration.objects.get_or_create(chiave = "DATA_MIGRAZIONE_FROM")
    if created:
        fDate.valore = (datetime.datetime.today() - datetime.timedelta(days=2)).strftime("%m/%d/%Y, %H:%M:%S")
        fDate.save()
        fromDate = fDate.valore 
    else:
        fromDate = (datetime.datetime.strptime(fDate.valore, "%m/%d/%Y, %H:%M:%S") - datetime.timedelta(days=2)).strftime("%m/%d/%Y, %H:%M:%S")


    tDate, created = Configuration.objects.get_or_create(chiave = "DATA_MIGRAZIONE_TO")
    if created:
        tDate.valore = datetime.datetime.today().strftime("%m/%d/%Y, %H:%M:%S")
        tDate.save()
        toDate = tDate.valore
    else:
        toDate = (datetime.datetime.strptime(tDate.valore, "%m/%d/%Y, %H:%M:%S") - datetime.timedelta(days=2)).strftime("%m/%d/%Y, %H:%M:%S")

    #dataBase = mysql.connector.connect(
    #    host ="gekosas.it",
    #    user ="gekosas_RoccoMySql",
    #    passwd ="NelMezzoDelCammin"
    #)
 
    #cursorObject = dataBase.cursor()
  
    #qry = "select * from gekosas_1102815production.inc_ord where Reg_date between '"+fromDate+"' and '"+toDate+"';"
    #cursorObject.execute(qry)
    
    #myresult = cursorObject.fetchall()
    
    #dataBase.close()

    fDate = Configuration.objects.get(chiave = "DATA_MIGRAZIONE_FROM")
    fDate.valore = fromDate
    fDate.save()

    tDate = Configuration.objects.get(chiave = "DATA_MIGRAZIONE_TO")
    tDate.valore = toDate
    tDate.save()
    
    return 