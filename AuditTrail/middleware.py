from .signals import set_current_request, clear_current_request


class AuditTrailMiddleware:
    """
    Middleware opzionale per catturare la richiesta HTTP corrente.
    Questo permette ai signals di registrare l'utente che ha effettuato l'operazione.
    
    Per utilizzarlo, aggiungi 'AuditTrail.middleware.AuditTrailMiddleware' 
    alla lista MIDDLEWARE in settings.py
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        # Imposta la request corrente prima di processare la view
        set_current_request(request)
        
        try:
            response = self.get_response(request)
        finally:
            # Pulisce la request dopo aver processato la view
            clear_current_request()
        
        return response
