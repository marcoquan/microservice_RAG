---
name: python-class-creator
description: >
  Guida alla creazione di nuove classi Python nel microservice template FastAPI di questo progetto.
  Usa questa skill ogni volta che l'utente vuole creare una nuova classe Python: Service, Mapper, Router,
  Model, Request, Response, Config, Client, Repository, Entità, Agente o classe astratta.
  Attivala anche quando si dice "crea un servizio", "aggiungi un endpoint", "nuova classe", "come faccio
  a registrare un servizio", "come uso @service", "dove metto la logica di business", o qualsiasi
  richiesta di aggiungere nuovo codice Python al progetto.
---

# Creare una nuova classe Python nel progetto

Questo progetto è un **microservice template** su FastAPI con un sistema di Dependency Injection
basato su decoratori Python. Prima di scrivere qualsiasi classe, identifica a quale categoria
appartiene: questo determina dove va il file, quali classi base estende e quali decoratori usare.

---

## 1. Mappa delle categorie

| Vuoi creare... | Cartella | Eredita da | Decoratore |
|---|---|---|---|
| Logica di business | `src/core/services/` | `_Service` | `@service` |
| Service con interfaccia | `src/core/services/` | `_Service` + `AbstractXxx` | `@service(as_type=AbstractXxx)` |
| Classe astratta per un Service | `src/core/services/` | `ABC` | nessuno |
| Mapper (conversione dati) | `src/core/mappers/` | nessuno | nessuno |
| Modello di dominio | `src/core/models/` | `BaseModel` (Pydantic) | nessuno |
| Request HTTP | `src/core/requests/` | `BaseModel` (Pydantic) | nessuno |
| Response HTTP | `src/core/responses/` | `BaseModel` (Pydantic) | nessuno |
| Endpoint HTTP | `src/core/routers/` | nessuno | nessuno (usa `APIRouter`) |
| Client HTTP verso altro ms | `src/core/clients/` | `_Service` | `@service` |
| Configurazione env | `src/common/configs/` | `BaseSettings` (pydantic-settings) | nessuno |
| Repository (DB/storage) | `src/core/repositories/` | `_Service` | `@service` |
| Agente LLM | `src/core/agents/` | `_Service` | `@service` |
| Entità ORM | `src/core/entities/` | dipende dall'ORM | nessuno |

---

## 2. Classi che fanno parte del Service Registry (usano `@service`)

Qualsiasi classe che **contiene logica**, ha **dipendenze da risorse** (DB, altri servizi, client HTTP,
modelli LLM) o viene **iniettata altrove** deve usare `@service`. Il decoratore la registra nel
`SERVICE_REGISTRY` e il framework la istanzia automaticamente all'avvio.

### 2a. Service semplice

La forma più comune. La classe contiene logica di business pura.

```python
# src/core/services/my_service.py
from src.common.core import service
from src.common.services import _Service

@service                          # ← OBBLIGATORIO: registra nel DI container
class MyService(_Service):        # ← OBBLIGATORIO: eredita da _Service

    def __init__(self):
        # Nessuna dipendenza → costruttore vuoto
        pass

    @_Service._log_and_handle_errors   # ← applica ai metodi business-critical
    async def do_something(self, data: str) -> str:
        # logica qui
        return data.upper()
```

**Ricorda**: dopo aver creato il file, aggiungi l'import in `src/core/services/__init__.py`:

```python
from .my_service import MyService
```

Senza questo import, `@service` non viene eseguito e il framework non vede mai la classe.

---

### 2b. Service con dipendenze da altri Service

Le dipendenze si dichiarano come **parametri del costruttore con type hint**.
Il resolver le inietta automaticamente — non serve configurare nulla manualmente.

```python
# src/core/services/rag_service.py
from src.common.core import service
from src.common.services import _Service
from src.core.services.embedding_client import EmbeddingClient   # dipendenza
from src.core.services.vector_store import VectorStore           # dipendenza

@service
class RagService(_Service):

    def __init__(self, embedding_client: EmbeddingClient, vector_store: VectorStore):
        # Il framework istanzia prima EmbeddingClient e VectorStore,
        # poi li passa qui automaticamente. Non usare new/costruttori manuali.
        self.embedding_client = embedding_client
        self.vector_store = vector_store

    @_Service._log_and_handle_errors
    async def search(self, query: str) -> list[str]:
        embedding = await self.embedding_client.embed(query)
        return await self.vector_store.find_similar(embedding)
```

---

### 2c. Service con interfaccia astratta (pattern Dependency Inversion)

Usalo quando vuoi che gli altri dipendano da un **contratto astratto** invece
dell'implementazione concreta. Questo rende il codice testabile e intercambiabile.

**Step 1 — Definisci l'interfaccia astratta** (nessun decoratore, nessuna classe base infrastrutturale):

```python
# src/core/services/abstract_rag_service.py
from abc import ABC, abstractmethod
from src.core.models.query_model import QueryModel, ResultModel

class AbstractRagService(ABC):

    @abstractmethod
    async def search(self, query: QueryModel) -> ResultModel:
        ...

    @abstractmethod
    async def index_document(self, content: str) -> None:
        ...
```

**Step 2 — Crea l'implementazione** con `@service(as_type=AbstractRagService)`:

```python
# src/core/services/rag_service_impl.py
from src.common.core import service
from src.common.services import _Service
from src.core.services.abstract_rag_service import AbstractRagService

@service(as_type=AbstractRagService)   # ← chi dichiara AbstractRagService riceve questa istanza
class RagServiceImpl(_Service, AbstractRagService):

    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store

    @_Service._log_and_handle_errors
    async def search(self, query: QueryModel) -> ResultModel:
        ...

    @_Service._log_and_handle_errors
    async def index_document(self, content: str) -> None:
        ...
```

**Come funziona**: chi scrive `def __init__(self, svc: AbstractRagService)` riceverà
automaticamente un'istanza di `RagServiceImpl`. Il type hint nell'`__init__` è la chiave
di lookup nel registry.

---

### 2d. Service con lifecycle asincrono (`post_construct` e `shutdown`)

Implementa questi metodi quando il Service ha bisogno di **risorse asincrone**:
connessioni DB, pool, caricamento modelli, warm-up indici.

```python
@service
class DatabaseService(_Service):

    def __init__(self):
        self.pool = None   # non ancora disponibile — viene creato in post_construct

    async def post_construct(self):
        """Chiamato dopo che TUTTI i servizi sono stati istanziati.
        Usa per aprire connessioni, caricare risorse costose, fare warm-up."""
        self.pool = await asyncpg.create_pool(dsn=settings.db_url)
        self.logger.info("Pool DB inizializzato.")

    async def shutdown(self):
        """Chiamato allo spegnimento in ordine INVERSO alla creazione.
        Usa per chiudere connessioni e liberare risorse."""
        await self.pool.close()
        self.logger.info("Pool DB chiuso.")
```

---

## 3. Classi che NON usano `@service`

### 3a. Modello di dominio

Rappresenta un concetto del dominio. È diverso dalla Request/Response HTTP — è la
rappresentazione interna, stabile rispetto ai cambiamenti dell'API.

```python
# src/core/models/document.py
from pydantic import BaseModel

class Document(BaseModel):
    id: str
    content: str
    metadata: dict = {}
```

---

### 3b. Request e Response HTTP

Separati dal modello di dominio perché il contratto HTTP può cambiare indipendentemente
dalla logica interna.

```python
# src/core/requests/ingest_request.py
from pydantic import BaseModel

class IngestRequest(BaseModel):
    text: str
    source: str | None = None
```

```python
# src/core/responses/ingest_response.py
from pydantic import BaseModel

class IngestResponse(BaseModel):
    document_id: str
    status: str
```

---

### 3c. Mapper

Converte tra livelli. Solo metodi statici, nessuna logica di business, nessun decoratore.

```python
# src/core/mappers/document_mapper.py
from src.core.models.document import Document
from src.core.requests.ingest_request import IngestRequest
from src.core.responses.ingest_response import IngestResponse
import uuid

class DocumentMapper:

    @staticmethod
    def from_request(req: IngestRequest) -> Document:
        return Document(id=str(uuid.uuid4()), content=req.text)

    @staticmethod
    def to_response(doc: Document) -> IngestResponse:
        return IngestResponse(document_id=doc.id, status="ok")
```

---

### 3d. Router (endpoint HTTP)

Riceve le richieste HTTP, converte in modelli di dominio tramite Mapper, delega al Service,
converte il risultato in response. **Non contiene mai logica di business diretta.**

```python
# src/core/routers/documents_router.py
from typing import Annotated
from fastapi import APIRouter, Depends
from src.common.core import provider_for
from src.core.services.rag_service_impl import RagServiceImpl
from src.core.services.abstract_rag_service import AbstractRagService
from src.core.mappers.document_mapper import DocumentMapper
from src.core.requests.ingest_request import IngestRequest
from src.core.responses.ingest_response import IngestResponse

documents_router = APIRouter(prefix="/documents")

@documents_router.post("", response_model=IngestResponse)
async def ingest_document(
    rag_service: Annotated[AbstractRagService, Depends(provider_for(AbstractRagService))],
    request: IngestRequest
) -> IngestResponse:
    document = DocumentMapper.from_request(request)
    await rag_service.index_document(document.content)
    return DocumentMapper.to_response(document)
```

Aggiungi il router in `src/core/routers/__init__.py`:

```python
from .documents_router import documents_router
__all__ = [..., documents_router]
```

---

### 3e. Configurazione con variabili d'ambiente

```python
# src/common/configs/my_service_config.py  (oppure src/core/ se è specifica del dominio)
from pydantic_settings import BaseSettings, SettingsConfigDict

class MyServiceSettings(BaseSettings):
    api_key: str = ""                  # override: MY_SERVICE_API_KEY=xxx
    base_url: str = "http://localhost" # override: MY_SERVICE_BASE_URL=http://...
    timeout: int = 30

    model_config = SettingsConfigDict(env_prefix="MY_SERVICE_", case_sensitive=False)

settings = MyServiceSettings()
```

Poi nel Service:

```python
from src.common.configs.my_service_config import settings

@service
class MyService(_Service):
    def __init__(self):
        self.api_key = settings.api_key
```

---

## 4. Il decoratore `@_Service._log_and_handle_errors`

Applica questo decoratore a ogni metodo **business-critical** del Service. Fa tre cose:
1. Logga l'inizio dell'esecuzione (con classe e nome metodo)
2. Logga il completamento con successo
3. Cattura qualsiasi eccezione, la logga con lo stack trace completo, e la **rilanvia**
   (il router sopra decide come tradurla in risposta HTTP)

```python
@_Service._log_and_handle_errors
async def my_method(self, param: str) -> str:
    # se viene sollevata un'eccezione qui, viene loggata e poi rilanciata
    return param
```

**Importante**: il wrapper è `async` — applica solo a metodi `async def`.

---

## 5. Il logger integrato

`_Service` espone automaticamente `self.logger`. Non serve importare nulla, non serve
configurare il logger nel costruttore.

```python
@service
class MyService(_Service):
    async def my_method(self):
        self.logger.info("Operazione avviata")
        self.logger.debug("Dettaglio debug")
        self.logger.warning("Attenzione")
        self.logger.error("Qualcosa è andato storto")
```

---

## 6. Client verso altri microservizi

I client verso altri microservizi sono anch'essi Service (usano `@service`) perché
possono essere iniettati in altri Service.

```python
# src/core/clients/other_service_client.py
from src.common.core import service
from src.common.services import _Service
from src.common.clients.generic_rest_client.rest_clients.async_rest_client import AsyncRestClient
from src.common.clients.generic_rest_client.rest_client_core.models import HttpMethod
from src.core.responses.other_response import OtherResponse

@service
class OtherServiceClient(_Service):

    def __init__(self):
        self._client = AsyncRestClient(
            service_name="other-service",
            api_base_url="http://other-service",
            port=8003,
            timeout=30.0
        )

    @_Service._log_and_handle_errors
    async def get_data(self, resource_id: str) -> OtherResponse:
        return await self._client.send_request(
            http_method=HttpMethod.GET,
            response_type=OtherResponse,
            resource=f"/data/{resource_id}"
        )
```

---

## 7. Checklist per non dimenticare nulla

Quando crei un nuovo Service, spunta tutti e tre:

- [ ] File creato in `src/core/services/my_service.py`
- [ ] Classe decorata con `@service` (o `@service(as_type=Abstract...)`)
- [ ] Classe eredita da `_Service` (e da `AbstractXxx` se usi il pattern interfaccia)
- [ ] Import aggiunto in `src/core/services/__init__.py` ← **senza questo il DI non funziona**

Quando crei un nuovo Router:

- [ ] File creato in `src/core/routers/my_router.py`
- [ ] Router aggiunto in `src/core/routers/__init__.py` → `__all__`

---

## 8. Sequenza consigliata per un nuovo endpoint completo

Se stai aggiungendo una funzionalità end-to-end, segui questo ordine:

1. **Model** → `src/core/models/` — il concetto di dominio
2. **Request + Response** → `src/core/requests/` e `src/core/responses/` — il contratto HTTP
3. **Mapper** → `src/core/mappers/` — conversione tra i livelli
4. **Service** → `src/core/services/` — la logica; aggiungi in `__init__.py`
5. **Router** → `src/core/routers/` — l'endpoint HTTP; aggiungi in `__init__.py`

Ogni passo ha il suo posto preciso. Se sei in dubbio su dove mettere del codice,
chiediti: *"questo è un contratto HTTP, un concetto di dominio, o logica di business?"*
e poi guarda la mappa nella sezione 1.
