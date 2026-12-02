"""Elenco ordini: filtro per data di consegna."""

import datetime as dt

from metodo.ordini.models import Ordine, StatoOrdine


def test_filtro_per_data_di_consegna(client, operatore):
    base = {"serie": "00040", "anno": 2026, "stato": StatoOrdine.CONSEGNATO}
    Ordine.objects.create(numero="0000001", data_consegna=dt.date(2026, 3, 1), **base)
    Ordine.objects.create(numero="0000002", data_consegna=dt.date(2026, 3, 15), **base)
    Ordine.objects.create(numero="0000003", data_consegna=None, stato=StatoOrdine.INSERITO, serie="00040", anno=2026)
    client.force_login(operatore)
    html = client.get("/ordini/", {"consegna_dal": "2026-03-10", "consegna_al": "2026-03-31"}).content.decode()
    assert "0000002" in html and "0000001" not in html and "0000003" not in html
    assert "15/03/2026" in html and 'name="consegna_dal" value="2026-03-10"' in html
    html = client.get("/ordini/", {"consegna_al": "2026-03-05"}).content.decode()
    assert "0000001" in html and "0000002" not in html
