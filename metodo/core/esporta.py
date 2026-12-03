"""Esportazioni Excel comuni: i tempi in formato sessagesimale (ore:minuti).

Un tempo (in ore decimali, come li calcola Metodo) si esporta avvolto in ``Ore``: nella cella va come durata di
Excel (frazione di giorno) con il formato ``[h]:mm``. Si legge 7:30 invece di 7,5, e resta un numero: si somma e
si filtra in Excel come gli altri (anche oltre le 24 ore: 165:15).
"""

from __future__ import annotations

import datetime as dt
import io
from decimal import Decimal
from typing import Any

from django.http import HttpResponse

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FORMATO_ORE = "[h]:mm"


class Ore:
    """Una durata in ore (Decimal, float o int; None = vuota) da esportare come ore:minuti."""

    __slots__ = ("ore",)

    def __init__(self, ore: Any) -> None:
        self.ore = None if ore is None or ore == "" else Decimal(str(ore))

    def testo(self) -> str:
        return hhmm(self.ore)


def hhmm(ore: Any) -> str:
    """7.5 → «7:30»; -0.25 → «-0:15»; None → «»."""
    if ore is None or ore == "":
        return ""
    minuti = round(Decimal(str(ore)) * 60)
    segno = "-" if minuti < 0 else ""
    minuti = abs(int(minuti))
    return f"{segno}{minuti // 60}:{minuti % 60:02d}"


def leggi_ore(testo: Any) -> Decimal:
    """Ore scritte da un utente: «7:30» (ore:minuti) oppure «7,5» / «7.5» (decimali). ValueError se non valide."""
    t = str(testo or "").strip().replace(" ", "")
    if ":" in t:
        segno = -1 if t.startswith("-") else 1
        ore_txt, _, min_txt = t.lstrip("+-").partition(":")
        if not (ore_txt.isdigit() and min_txt.isdigit() and len(min_txt) == 2 and int(min_txt) < 60):
            raise ValueError(f"Ore non valide: {testo!r} (scrivi ore:minuti, es. 7:30)")
        return segno * (Decimal(int(ore_txt)) + Decimal(int(min_txt)) / 60).quantize(Decimal("0.01"))
    try:
        d = Decimal(t.replace(",", "."))
    except ArithmeticError:
        raise ValueError(f"Ore non valide: {testo!r}") from None
    if not d.is_finite():
        raise ValueError(f"Ore non valide: {testo!r}")
    return d


def valore_cella(v: Any) -> tuple[Any, str | None]:
    """Valore per openpyxl e formato numerico della cella (None = quello di base)."""
    if isinstance(v, Ore):
        if v.ore is None:
            return None, None
        return float(v.ore) / 24, FORMATO_ORE
    if isinstance(v, Decimal):
        return float(v), None
    if isinstance(v, dt.datetime):
        from django.utils import timezone

        return (timezone.localtime(v).replace(tzinfo=None) if timezone.is_aware(v) else v), "DD/MM/YYYY HH:MM"
    if isinstance(v, dt.date):
        return v, "DD/MM/YYYY"
    return v, None


def xlsx(nome: str, intestazione: list[str], righe: list[list[Any]], foglio: str = "") -> HttpResponse:
    """Un foglio Excel con intestazione in grassetto, bloccata, filtri e larghezze adatte."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    if foglio:
        ws.title = foglio[:31]
    ws.append(intestazione)
    for c in ws[1]:
        c.font = Font(bold=True)
    larghezze = [len(str(t)) for t in intestazione]
    for r in righe:
        valori = [valore_cella(v) for v in r]
        ws.append([v for v, _ in valori])
        riga = ws.max_row
        for i, (v, formato) in enumerate(valori, start=1):
            if formato:
                ws.cell(riga, i).number_format = formato
            if i <= len(larghezze):
                larghezze[i - 1] = max(larghezze[i - 1], min(len(str(v)) if v is not None else 0, 60))
            else:
                larghezze.append(min(len(str(v)) if v is not None else 0, 60))
    for i, w in enumerate(larghezze, start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(8, w + 2)
    ws.freeze_panes = "A2"
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type=XLSX)
    resp["Content-Disposition"] = f'attachment; filename="{nome}"'
    return resp
