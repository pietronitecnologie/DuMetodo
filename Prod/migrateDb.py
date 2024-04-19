from calendar import month
import datetime
from .models import Configuration, Ordine
import mysql.connector
from django.shortcuts import render
from .orders import insertLinea, scSyncOrders
from Reports.models import gekoSAS_orders
import os


def scLoadOrderFromGeko():
    # Connect to the gekosas database
    gekosas_db = mysql.connector.connect(
        host="gekosas.it",
        user="gekosas_RoccoMySql",
        passwd="NelMezzoDelCammin",
        database="gekosas_1102815production"  # Specify the database name
    )
    gekosas_cursor = gekosas_db.cursor(dictionary=True)

    # Get the last migrated ID or create it if it doesn't exist
    last_migration_id, created = Configuration.objects.get_or_create(chiave="ID_MIGRAZIONE")
    if created:
        qry = "SELECT * FROM gekosas_1102815production.inc_ord ORDER BY id DESC LIMIT 1;" 
        gekosas_cursor.execute(qry)

        last_migration_id.valore = gekosas_cursor.fetchall()[0]['id']
        print(last_migration_id.valore)
        last_migration_id.save()

    # Fetch 50 records from gekosas database starting from the last migrated ID
    gekosas_cursor.execute("SELECT * FROM inc_ord WHERE id <= %s ORDER BY id DESC LIMIT 50", (last_migration_id.valore,))
    rows = gekosas_cursor.fetchall()

    # Close gekosas database connection
    gekosas_db.close()

    # Write fetched records into the metodo database
    for row in rows:
        try:
            geko_order = gekoSAS_orders.objects.get_or_create(
                Per_rif=row['Per_rif'],
                Ser_num=row['Ser_num'],
                Ord_num=row['Ord_num'],
                Appendice=row['Appendice'],
                Row_num=row['Row_num'],
                Reg_date=row['Reg_date'],
                Cons_date=row['Cons_date'],
                Cod_art=row['Cod_art'],
                Variante=row['Variante'],
                Quant=row['Quant'],
                Prezzo=row['Prezzo'],
                Sc_1=row['Sc_1'],
                Sc_2=row['Sc_2'],
                Sc_3=row['Sc_3'],
                Sc_4=row['Sc_4'],
                Sc_5=row['Sc_5'],
                Sc_uni=row['Sc_uni'],
                Prezzo_fin=row['Prezzo_fin'],
                Arr_date=row['Arr_date'],
                Status=row['Status'],
                cons_geko=row['cons_geko'],
                note=row['note'],
                autnote=row['autnote'],
                notedmg=row['notedmg'],
                autdmg=row['autdmg'],
                rif_magazzino=row['rif_magazzino'],
                rif_serie=row['rif_serie'],
                cliente=row['cliente'],
                manca=row['manca'],
                scorta=row['scorta'],
                cl=row['cl']
            )
        except:
            pass
       # geko_order.save()
    # Update the last migrated ID
    last_migration_id.valore = rows[-1]['id'] if rows else last_migration_id.valore
    last_migration_id.save()

    return last_migration_id.valore

def createOrderFromGeko():
    orders = Ordine.objects.all().values_list('rif_ordine', flat=True)
    rows = gekoSAS_orders.objects.exclude(Ord_num__in = orders)

    for row in rows:

        if row.Status == 'Consegnato':
            stato = 'CON'        
        elif row.Status == 'Lavorazione':
            stato = 'Lav'
        elif row.Status == 'Bloccato':
            stato = 'BLC'
        else:
            stato = 'INS'

        if row.cons_geko:
            data_consegna = datetime.datetime.strptime(row.cons_geko, "%d/%m/%Y")
        else:
            data_consegna = None
            
        insertLinea(ordine=row.Ord_num, data_consegna=data_consegna, data_scadenza=row.Cons_date, anno=row.Per_rif.strip(), articolo=row.Cod_art, qta=row.Quant, prezzo_ea=row.Prezzo_fin, variante=row.Variante, sconto=row.Sc_uni, magazzino=row.rif_magazzino, cliente=row.cliente, serie=row.Ser_num, n_riga=row.Row_num.strip(),stato=stato, appendice ="0")


    return rows.count()


