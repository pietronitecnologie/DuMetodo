from django.urls import path, include

from Prod.ddt import vwDDT, vwGeneraBollaDaDDT
from Prod.files import vwCreaPhoto, vwListaPhoto
from Prod.inventario import vwInventario, vwAddInventario, vwRichiestaMateriale, vwDistinteBase, vwAnagraficaComponenti, vwAnagraficaFiniti, vwInserimentoManualeDDT, vwMaterialiDDT, vwImportaDDTDaFile, vwImportaDDTDaXML
from Prod.views import *
from Prod.traccia import *
from Prod.orders import *
from Prod.console import *
from Prod.etichette import *
from Prod.allocazione import *
from Prod.pianificazione import vwPianificazione, vwAggiornaSoglia, export_pianificazione_xlsx, send_pianificazione_report_email
from Prod.annunci import vwListaAnnunci, vwCreaAnnuncio, vwModificaAnnuncio, vwToggleAnnuncio


urlpatterns = [
    path('', vwProductionHome, name='ProductionHome'),
    path('annuncioGeko', vwAnnuncioGeko, name="AnnuncioGeko"),
    path('annunci', vwListaAnnunci, name="ListaAnnunci"),
    path('annunci/nuovo', vwCreaAnnuncio, name="CreaAnnuncio"),
    path('annunci/<int:annuncio_id>/modifica', vwModificaAnnuncio, name="ModificaAnnuncio"),
    path('annunci/<int:annuncio_id>/toggle', vwToggleAnnuncio, name="ToggleAnnuncio"),
    path('TracciaBatteria', vwTracciaBatteria, name="TracciaBatteria"),
    path('ListaBatterie', vwListBatterie, name="ListaBatterie"),
    path('ListaCavi', vwListCavi, name="ListaCavi"),
    path('genCode', genCodiceBatteria, name="GeneraCodice"),
    path('print', vwPrint, name="Print"),
    path('wotHandle', wotHandle, name="GestioneWOT"),
    path('vwListaOrdini', vwListaOrdini, name="ListaOrdini"),
    path('vwOrdiniBoard', vwOrdiniBoard, name="OrdiniBoard"),
    path('vwOrdiniBoardPulsanti', vwOrdiniBoardPulsanti, name="OrdiniBoardPulsanti"),
    path('vwEsportaOrdini', vwEsportaOrdini, name="EsportaOrdini"),
    path('vwPianificazione', vwPianificazione, name="Pianificazione"),
    path('vwAggiornaSoglia', vwAggiornaSoglia, name="AggiornaSoglia"),
    path('vwListaArticoli', vwListaArticoli, name="ListaArticoli"),
    path('vwOrdine', vwOrdine, name="ModalOrdine"),
    path('setOrdine', setOrdine,  name="SettaOrdine"),
    path('creaTraccia', vwCreaTraccia, name="CreaTraccia"),
    path('listaTracce', vwListaTracce, name="ListaTracce"),
    path('tracciaQualita', vwControlloQlta, name="TracciaQualita"),
    path('listaQualita', vwListaQlta, name="ListaQualita"),
    path('creaDisplay', vwCreaDisplay, name="CreaDisplay"),
    path('listaDisplay', vwListaDisplay, name="ListaDisplay"),
    path('loadOrders', vwloadOrders, name="CaricaOrdini"),
    path('insertTracciaCavi', insertTracciaCavi, name="InserisciCavo"),
    path('vwConsole/', vwConsole, name="Console"),
    path('vwLog/', vwLog, name="Log"),
    path('creaReclamo', vwCreaReclamo, name="CreaReclamo"),
    path('listaReclamo', vwListaReclamo, name="ListaReclamo"),
    path('creaLottoCommessa', vwCreaLottoCommessa, name="CreaLottoCommessa"),
    path('attivaProduzione', vwAttivaProduzione, name="AttivaProduzione"),
    path('consegna', vwConsegna, name="Consegna"),
    path('consegnaSingolo', vwConsegnaSingolo, name="ConsegnaSingolo"),
    path('vwddt', vwDDT, name="DDT"),
    path('vwddt/generaBolla', vwGeneraBollaDaDDT, name="GeneraBollaDaDDT"),
    path('vwCreaFoto/', vwCreaPhoto, name='CreaFoto'),
    path('vwListaFoto/', vwListaPhoto, name='ListaFoto'),
    path('vwEtichette/', vwEtichette, name='Etichette'),
    path('vwRistampaEtichette/', vwRistampaEtichette, name='RistampaEtichette'),
    path('vwScorporazioneMassa/', vwScorporazioneMassa, name='ScorporazioneMassa'),
    path('vwInserimentoManuale/', vwInserimentoManuale, name='InserimentoManuale'),
    path('vwImportaOrdiniXML/', vwImportaOrdiniXML, name='ImportaOrdiniXML'),
    path('vwInventario/', vwInventario, name='Inventario'),
    path('vwAddInventario/', vwAddInventario, name='AddInventario'),
    path('vwDeleteNote/', vwDeleteNote, name="Cancella Nota"),
    path('vwRichiestaMateriale/', vwRichiestaMateriale, name='Richiesta Materiale'),
    path('vwDistinteBase/', vwDistinteBase, name='Distinte Base'),
    path('vwAnagraficaComponenti/', vwAnagraficaComponenti, name='Anagrafica Componenti'),
    path('vwAnagraficaFiniti/', vwAnagraficaFiniti, name='Anagrafica Finiti'),
    path('tabulatiSettimanali/', vwTabulatiSettimanali, name="tabulatiSettimanali"),
    path('tabulatiScorte/', vwTabulatiScorte, name="tabulatiScorte"),
    path('tabulatiAnagrafica/', vwCommessePerTabulati, name="tabulatiAnagrafica"),
    path('inserimentoManualeDDT/', vwInserimentoManualeDDT, name='inserimento_manuale_ddt'),
    path('inserimentoManualeDDT/materiali/', vwMaterialiDDT, name='materiali_ddt'),
    path('importaDDTFile/', vwImportaDDTDaFile, name='importa_ddt_file'),
    path('importaDDTXML/', vwImportaDDTDaXML, name='importa_ddt_xml'),
    
    # URLs per gestione scadenze ordini
    path('ordine/<int:ordine_id>/storico-scadenze/', storico_scadenze_ordine, name='storico_scadenze_ordine'),
    path('ordine/<int:ordine_id>/cambia-ordine/', vwCambiaOrdine, name='cambia_ordine'),

    # URLs per esportazione e invio email report pianificazione
    path('exportPianificazioneXLSX', export_pianificazione_xlsx, name="ExportPianificazioneXLSX"),
    path('sendPianificazioneReportEmail', send_pianificazione_report_email, name="SendPianificazioneReportEmail"),
]