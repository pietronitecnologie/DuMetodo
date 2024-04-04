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
from django.shortcuts import render
from .orders import insertLinea, parseOrderFromFiles
import os
import datetime
import logging
logger = logging.getLogger(__name__)


def migrateFromGeko():
    dataBase = mysql.connector.connect(
            host ="gekosas.it",
            user ="gekosas_RoccoMySql",
            passwd ="NelMezzoDelCammin"
        )
    cursorObject = dataBase.cursor()

    idMig, created = Configuration.objects.get_or_create(chiave = "ID_MIGRAZIONE")
    if created:
        qry = "SELECT * FROM gekosas_1102815production.inc_ord ORDER BY id DESC LIMIT 1;" 
        cursorObject.execute(qry)

        idMig.valore = cursorObject.fetchall()[0][0]
        idMig.save()

    qry = "select * from gekosas_1102815production.inc_ord where id <="+str(idMig.valore) +" ORDER BY id DESC limit 50;"
    cursorObject.execute(qry)
    
    rows = cursorObject.fetchall()

    dataBase.close()

    for row in rows:
        id           = row[0]
        Per_rif      = row[1]
        Ser_num      = row[2]
        Ord_num      = row[3]
        Appendice    = row[4]
        Row_num      = row[5]
        Reg_date     = row[6]
        Cons_date    = row[7]
        Cod_art      = row[8]
        Variante     = row[9]
        Quant        = row[10]
        Prezzo       = row[11]
        Sc_1         = row[12]
        Sc_2         = row[13]
        Sc_3         = row[14]
        Sc_4         = row[15]
        Sc_5         = row[16]
        Sc_uni       = row[17]
        Prezzo_fin   = row[18]
        Arr_date     = row[19]
        Status       = row[20]
        cons_geko    = row[21]
        note         = row[22]
        autnote      = row[23]
        notedmg      = row[24]
        autdmg       = row[25]
        rif_magazzino= row[26]
        rif_serie    = row[27]
        cliente      = row[28]
        manca        = row[29]
        scorta       = row[20]
        cl           = row[31]


        if Status == 'Consegnato':
            stato = 'CON'        
        elif Status == 'Lavorazione':
            stato = 'Lav'
        elif Status == 'Bloccato':
            stato = 'BLC'
        else:
            stato = 'INS'

        if cons_geko:
            data_consegna = datetime.datetime.strptime(cons_geko, "%d/%m/%Y")
        else:
            data_consegna = None
            
        insertLinea(ordine=Ord_num, data_consegna=data_consegna, data_scadenza=Cons_date, anno=Per_rif, articolo=Cod_art, qta=Quant, prezzo_ea=Prezzo_fin, variante=Variante, sconto=Sc_uni, magazzino=rif_magazzino, cliente=cliente, serie=rif_serie, n_riga=Row_num,stato=stato)
    
    idMig = Configuration.objects.get(chiave = "ID_MIGRAZIONE")
    idMig.valore = str(float(idMig.valore) - 50.0)
    idMig.save()

    return rows


def migrateRequest(request):
    ##rows = migrateFromGeko()
    extract_dir = 'Metodo/media/attachmentExtract/'
    data = []
    for file_name in os.listdir(extract_dir):
        if file_name.lower().endswith('.txt'):
            file_path = os.path.join(extract_dir, file_name)
            try:
                #Parse txt file
                with open(file_path, 'rb') as file:
                    lines = file.readlines()
                    if lines:
                        #Parse Header
                        headers = lines[0].decode('utf-8').strip().split('@')
                        #Parse order lines
                        for line in lines[1:]:
                            d = {}
                            values = line.decode('utf-8').strip().split('@')
                            for i in range(len(headers)):
                                d[headers[i]] = values[i]
                            
                            #insert line in database
                            data_scadenza = datetime.datetime.strptime(d['Data consegna'].strip(), "%d%m%Y") 

                            insertLinea(ordine=d['N.ro Ordine'].strip(), data_consegna=None, data_scadenza=data_scadenza, anno=d['Periodo riferimento'].strip(), articolo=d['Cod. Articolo'].strip(), 
                                        qta=d['Quantita'].strip(), prezzo_ea=d['Prezzo finale'].strip(), variante=d['Variante'].strip(), sconto=d['Sconto unitario'].strip(), 
                                        magazzino='', cliente='', serie=d['Serie numerazione'].strip(), n_riga=d['N.ro prog. riga'].strip(), stato='INS')
                #Remove file
                os.remove(file_path)

            except Exception as e:
                logger.error(f"Error parsing text file '{file_name}': {e}")

  

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Ordini',
        'action': 'migration',
        'debug': data,
    }

    return render(request, template_name='tplDebug.html', context=context)