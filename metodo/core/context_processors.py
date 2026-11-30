import hashlib

from django.http import HttpRequest

from .permessi import is_cliente, is_fornitore


def ruoli(request: HttpRequest) -> dict[str, object]:
    """Identità dell'utente; i permessi nei template si leggono con ``perms.core.<funzione>``."""
    return {"is_cliente": is_cliente(request.user), "is_fornitore": is_fornitore(request.user)}


def azienda(request: HttpRequest) -> dict[str, object]:
    from metodo.configurazione import servizi as config

    from .versione import versione

    logo = config.leggi("azienda.logo")
    return {
        # Parte dell'impronta del logo nell'indirizzo: cambiato il logo, il browser non usa quello vecchio.
        "logo_azienda": (hashlib.sha256(logo.encode()).hexdigest()[:10] if logo else ""),
        "versione_metodo": versione(),
        "nome_fornitore": config.leggi("azienda.nome_fornitore") or "Fornitore",
        # Metodo v3: più clienti, ognuno con il suo nome (Clienti committenti); qui l'etichetta generica.
        "nome_cliente": "Cliente",
    }


def navigazione(request: HttpRequest) -> dict[str, object]:
    from django.utils import timezone

    from .menu import menu_utente

    postazione = None
    if getattr(request.user, "is_authenticated", False):
        from metodo.timbrature.servizi import postazione_del_pc

        postazione = postazione_del_pc(request)
    contesto: dict[str, object] = {
        "menu": menu_utente(request.user, request.path, postazione, _ambito(request), *_clienti(request)),
        "oggi": timezone.localdate(),
    }
    if getattr(request.user, "is_authenticated", False):
        from django import forms

        from metodo.ordini.selezione import CampoOrdine, WidgetOrdine

        class VaiOrdine(forms.Form):
            ordine = CampoOrdine(
                required=False, widget=WidgetOrdine(attrs={"id": "dm-vai-ordine", "placeholder": "Vai all'ordine…"})
            )

        contesto["vai_ordine"] = VaiOrdine()
        from metodo.committenti import servizi as committenti

        elenco = list(committenti.accessibili(request.user))
        if len(elenco) > 1:  # con un solo committente il selettore non serve
            contesto["committenti_utente"] = elenco
            contesto["committente_corrente"] = committenti.corrente(request)
        from .cronologia import precedente

        contesto["pagina_precedente"] = precedente(request)
        contesto["ordini_marcati"] = set(request.session.get("ordini_marcati") or [])  # segnalibri 🔖
        from .manuale import capitolo_per

        vista = getattr(getattr(request, "resolver_match", None), "view_name", None)
        contesto["capitolo_manuale"] = capitolo_per(vista)
        contesto["nel_manuale"] = vista == "manuale"
    return contesto


def _ambito(request: HttpRequest) -> list:  # type: ignore[type-arg]
    from metodo.committenti.funzioni import ambito

    return ambito(request) if request.user.is_authenticated else []


def _clienti(request: HttpRequest) -> tuple:  # type: ignore[type-arg]
    """Tutti i committenti dell'utente e quello scelto in alto (per dividere il menu per cliente)."""
    if not request.user.is_authenticated:
        return [], None
    from metodo.committenti import servizi

    return list(servizi.accessibili(request.user)), servizi.corrente(request)
