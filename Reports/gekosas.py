import mysql.connector


def consegneAltro():
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
  
    qry = "select Ord_num, Reg_date, Cons_date,status , note ,notedmg , rif_magazzino,Per_rif,cliente ,cl ,Ser_num from gekosas_1102815production.inc_ord where (status ='In spedizione' and rif_magazzino <> 701) and (status ='In spedizione' and rif_magazzino <> 711) and cl=0 GROUP BY Ord_num, Reg_date, Cons_date, STATUS , note, notedmg, rif_magazzino, Per_rif,cliente ,cl,ser_num order by Ord_num"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult


def consegneMontaggio():
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
  
    qry = "select Ord_num, Reg_date, Cons_date,status , note ,notedmg , rif_magazzino,Per_rif,cliente ,cl ,Ser_num from gekosas_1102815production.inc_ord where status ='In spedizione' and rif_magazzino = '701' and cliente <> '00001809' and cl='0' GROUP BY Ord_num, Reg_date, Cons_date, STATUS , note, notedmg, rif_magazzino, Per_rif,cliente ,cl,ser_num order by Ord_num"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult


def consegneSciolti():
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
  
    qry = " select Ord_num, Reg_date, Cons_date,status , note ,notedmg , rif_magazzino,Per_rif,cliente ,cl ,Ser_num from gekosas_1102815production.inc_ord where status ='In spedizione' and rif_magazzino = '711' and cl='0' GROUP BY Ord_num, Reg_date, Cons_date, STATUS , note, notedmg, rif_magazzino, Per_rif,cliente ,cl,ser_num order by Ord_num"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult


def consegneSchindler():
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
  
    qry = "select Ord_num, Reg_date, Cons_date,status , note ,notedmg , rif_magazzino,Per_rif,cliente ,cl ,Ser_num from gekosas_1102815production.inc_ord where status ='In spedizione' and cliente = '00001809' and cl='0' GROUP BY Ord_num, Reg_date, Cons_date, STATUS , note, notedmg, rif_magazzino, Per_rif,cliente ,cl,ser_num order by Ord_num"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult

def consegneContoLavoro():
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
  
    qry = "select Ord_num, Reg_date, Cons_date,status , note ,notedmg , rif_magazzino,Per_rif,cliente ,cl ,Ser_num from gekosas_1102815production.inc_ord where status ='In spedizione' and cl=1 GROUP BY Ord_num, Reg_date, Cons_date, STATUS , note, notedmg, rif_magazzino, Per_rif,cliente ,cl,ser_num order by Ord_num"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult

def suddivisioneTotale():
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
    qry = "select Ord_num,Cod_art, Variante, Quant, Status, Prezzo_fin, Cons_date, Quant * cast(replace(Prezzo_fin,',','.') as decimal(10,4)) as Totale  from gekosas_1102815production.inc_ord  where cons_date >= now() - INTERVAL 15 day and cons_date <= now() + INTERVAL 15 day order by ord_num desc;"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult


def statisticheTotale():
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
    #TODO togliere codici che riportano nelle quantita i metri invece che i pezzi
    qry = "select YEAR(cons_date), MONTH(cons_date), sum(Quant) from gekosas_1102815production.inc_ord where cons_date <= now() group by YEAR(cons_date),MONTH(cons_date);"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult

def syncOrdini(date):
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
  
    qry = "select * from gekosas_1102815production.inc_ord where Reg_date >="+date+" order by id;"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult

def statisticheDiProduzione(dateIn,dateOut):
    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()
    qry = "select Ord_num,Cod_art, Variante, Quant, Status, Prezzo_fin, Cons_date, Quant * cast(replace(Prezzo_fin,',','.') as decimal(10,4)) as Totale  from gekosas_1102815production.inc_ord  where cons_date >='"+dateIn+"' and cons_date <='"+dateOut+"' order by ord_num desc;"
    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult
    pass

def getCustomQuery(testo, criterio, len):

    if criterio == "articolo":
        qry = "select Ord_num,Cod_art, Variante, Quant, Status, Prezzo_fin, Cons_date from gekosas_1102815production.inc_ord where Cod_art like '"+testo+"' order by cons_date desc limit "+len+";"
    elif criterio == "commessa":
        qry = "select Ord_num,Cod_art, Variante, Quant, Status, Prezzo_fin, Cons_date from gekosas_1102815production.inc_ord where Ord_num like '"+testo+"' order by cons_date desc limit "+len+";"
    else:
        qry = ''

    dataBase = mysql.connector.connect(
        host ="gekosas.it",
        user ="gekosas_RoccoMySql",
        passwd ="NelMezzoDelCammin"
    )
 
    cursorObject = dataBase.cursor()

    cursorObject.execute(qry)
    
    myresult = cursorObject.fetchall()
    
    dataBase.close()
    return myresult
    pass