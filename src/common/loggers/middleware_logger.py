import time
from starlette.requests import Request
from starlette.responses import Response
from typing import Callable
from src.common.loggers import get_logger

logger = get_logger(__name__)


async def log_requests_middleware(request: Request, call_next: Callable) -> Response:
    """
    Questo middleware logga l'inizio, la fine, e il tempo di esecuzione
    di ogni richiesta ricevuta dall'applicazione.
    """
    
    # 1. Log dell'inizio della chiamata
    logger.info(
        f"Inizio richiesta: {request.method} {request.url.path}"
    )
    
    start_time = time.time()

    try:
        # 2. Esegui la rotta
        response = await call_next(request)
        
    except Exception as e:
        # 3. Log in caso di eccezione non gestita
        process_time = (time.time() - start_time) * 1000  # In millisecondi
        logger.error(
            f"Errore richiesta: {request.method} {request.url.path} - "
            f"Completata in {process_time:.2f}ms - Status: 500 - "
            f"Errore: {e}",
            exc_info=True
        )
        # Assicurati di rilanciare l'eccezione o di restituire una risposta
        # Se hai un exception_handler, questo loggherà l'errore prima che 
        # l'handler prenda il controllo.
        raise e

    # 4. Calcola il tempo e logga la fine della chiamata
    process_time_ms = (time.time() - start_time) * 1000
    
    # Aggiungiamo il tempo di processo agli header della risposta
    # (è una best practice utile per il debug)
    response.headers["X-Process-Time-Ms"] = f"{process_time_ms:.2f}"

    logger.info(
        f"Fine richiesta: {request.method} {request.url.path} - "
        f"Completata in {process_time_ms:.2f}ms - "
        f"Status: {response.status_code}"
    )
    
    return response