"""Aiuti comuni ai test."""


def con_tutte_le_funzioni(committente):
    """Accende per il cliente tutte le funzioni, anche quelle specifiche del predefinito (DMG): nei test che usano
    consegne, DDT e magazzino con un secondo cliente."""
    from metodo.committenti import funzioni

    funzioni.salva(committente, {f.codice for f in funzioni.registro()})
    committente.refresh_from_db()
    return committente
