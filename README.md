# Prototipo RAG — Q&A su Documenti (Python + FastAPI)

> **Per un LLM che si approccia a questo progetto**: questo README è la tua mappa.
> Leggilo dall'inizio alla fine prima di toccare qualsiasi file.
> L'architettura è volutamente rigida e convenzionale: ogni concetto ha un posto preciso.
> Se sai dove si trova ogni pezzo, il resto viene da solo.

---

## In breve

Un prototipo **RAG (Retrieval-Augmented Generation)** per fare domande a un piccolo insieme di documenti
(pdf, docx, md, txt) e ottenere risposte basate sul loro contenuto, con le fonti.

| | |
|---|---|
| **Due endpoint** | `POST /ingest` indicizza i documenti, `POST /query` risponde a una domanda |
| **Embedding in locale** | modello Hugging Face (`BAAI/bge-m3`), configurabile con una sola variabile |
| **Risposte** | generate da Claude, solo sul contesto recuperato |
| **Persistenza** | ChromaDB (vettori) e Redis (cache semantica), in container |
| **Qualità misurabile** | valutazione RAGAS con esperimenti confrontabili su LangSmith |

## Architettura

### Il microservizio

Un framework di Dependency Injection in Python puro: ogni concetto ha un posto preciso e
ogni funzionalità segue la stessa struttura a livelli.

![Architettura generale del microservizio](docs/diagrams/architettura-generale.png)

- **`src/core`** contiene il dominio: Router → Mapper → Service → Repository, più Model, Entity, Request e Response.
- **`src/common`** contiene l'infrastruttura condivisa, senza logica di business.
- **All'avvio** `@service` registra le classi, il resolver le istanzia in ordine topologico leggendo i type hint di `__init__`, `AppContext` le conserva e `lifespan` coordina startup e shutdown.

### Il sistema RAG

![Architettura del sistema RAG](docs/diagrams/architettura-rag.png)

**`POST /ingest`** — indicizza i documenti:

1. `DocumentLoaderService` legge i file indicati (una cartella o un singolo file).
2. `ChunkerService` li divide in blocchi, con una strategia per formato.
3. `HuggingFaceEmbeddingProvider` calcola i vettori, in locale.
4. `VectorStoreRepository` cancella i vecchi blocchi del documento e salva i nuovi; i file invariati (stesso `content_hash`) vengono saltati.

**`POST /query`** — risponde a una domanda:

1. La domanda diventa un vettore.
2. ChromaDB restituisce i 5 blocchi più simili.
3. `ClaudeAgent` costruisce il prompt con il contesto e chiede la risposta a Claude, dopo aver controllato la cache semantica su Redis.

La **valutazione** (`eval/`) interroga l'app come un utente e misura le risposte: vedi [`eval/README.md`](eval/README.md).

I grafici sono in `docs/diagrams/`: i file `.excalidraw` si aprono e si modificano su [excalidraw.com](https://excalidraw.com), da cui si possono riesportare SVG e PNG.

## Avvio rapido

Servono Podman o Docker. Con Podman, la macchina virtuale deve avere circa 8 GiB di memoria
(`podman machine set --memory 8192`).

```bash
cp config.env.example config.env     # poi compila ANTHROPIC_API_KEY e, se serve, le chiavi LangSmith
podman compose up -d --build         # oppure: docker compose up -d --build
```

Il **primo avvio** scarica il modello di embedding (alcuni GB, una sola volta: resta nel volume `hf_cache`).
Poi:

```bash
curl http://localhost:8002/health

# indicizza i documenti della cartella data/
curl -X POST http://localhost:8002/ingest -H 'Content-Type: application/json' \
     -d '{"file_path": "/app/data"}'

# fai una domanda
curl -X POST http://localhost:8002/query -H 'Content-Type: application/json' \
     -d '{"question": "How many PTO days are full-time employees entitled to?"}'
```

La risposta contiene `answer` e `sources` (i blocchi usati). Per sviluppare, testare e valutare vedi
[Avvio dell'applicazione](#avvio-dellapplicazione) e [Evaluation](#evaluation).

## Stack

| Area | Tecnologia |
|---|---|
| API | FastAPI, Gunicorn con worker Uvicorn |
| Embedding | `sentence-transformers` + `torch`, modello `BAAI/bge-m3` (locale) |
| Vector store | ChromaDB |
| LLM | Claude (Anthropic) tramite LangChain |
| Cache | Redis Stack, cache semantica (`langchain-redis`) |
| Osservabilità e valutazione | LangSmith, RAGAS |
| Ambiente | Python 3.13, `uv`, Podman / Docker Compose |

---

## Indice

0. [In breve, architettura, avvio rapido e stack](#in-breve)
1. [Cos'è questo progetto](#cosè-questo-progetto)
2. [Struttura delle directory](#struttura-delle-directory)
3. [Il cuore del framework: src/common/](#il-cuore-del-framework-srccommon)
4. [Il decoratore @service e il Service Registry](#il-decoratore-service-e-il-service-registry)
5. [Il sistema di Dependency Injection automatica](#il-sistema-di-dependency-injection-automatica)
6. [AppContext — il contenitore dei servizi a runtime](#appcontext--il-contenitore-dei-servizi-a-runtime)
7. [Lo script lifespan — startup e shutdown](#lo-script-lifespan--startup-e-shutdown)
8. [La classe base _Service](#la-classe-base-_service)
9. [Come aggiungere un endpoint al prototipo RAG](#come-aggiungere-un-endpoint-al-prototipo-rag)
10. [Il client HTTP generico](#il-client-http-generico)
11. [Configurazione e variabili d'ambiente](#configurazione-e-variabili-dambiente)
12. [Avvio dell'applicazione](#avvio-dellapplicazione)
13. [Flussi RAG end-to-end](#flussi-rag-end-to-end)
14. [Convenzioni](#convenzioni)

---

## Cos'è questo progetto

Un **prototipo RAG (Retrieval-Augmented Generation)** per Q&A su 5-10 documenti, costruito su [FastAPI](https://fastapi.tiangolo.com/).

**Due soli flussi:**

| Endpoint | Scopo |
|---|---|
| `POST /ingest` | Carica documenti, li spezza in chunk, genera embedding, persiste su disco |
| `POST /query` | Riceve una domanda, recupera i chunk rilevanti, chiama l'LLM, restituisce la risposta |

Il sistema si basa su un framework di **Dependency Injection** in Python puro che fornisce:

- `@service` + `dependency_resolver` — istanziazione automatica dei servizi in ordine topologico
- `AppContext` — singleton con tutte le istanze a runtime
- `lifespan` — startup e shutdown ordinati
- Classe base `_Service` con logger e gestione errori integrati
- Middleware di logging HTTP con timing
- Endpoint `/health` già configurato

---

## Struttura delle directory

```
.
├── pyproject.toml                    # Dipendenze e metadati del progetto (uv)
├── uv.lock                           # Versioni bloccate delle dipendenze
├── .python-version                   # Python 3.13
├── Dockerfile                        # Immagine dell'app
├── docker-compose.yml                # App + ChromaDB + Redis Stack
├── config.env.example                # Modello di configurazione (config.env NON si committa)
├── data/                             # Documenti da indicizzare (montata in /app/data)
├── tests/                            # Test automatici (pytest)
├── eval/                             # Valutazione RAGAS + LangSmith (vedi eval/README.md)
├── docs/                             # Grafici (docs/diagrams), specifiche e piani
│
└── src/
    ├── app.py                        # Crea l'istanza FastAPI e registra i router
    │
    ├── common/                       # INFRASTRUTTURA — non modificare salvo estensioni
    │   ├── core/
    │   │   ├── service_registry.py   # Registro globale + decoratore @service
    │   │   ├── dependency_resolver.py# Risolve e istanzia i servizi in ordine topologico
    │   │   ├── app_context.py        # Contenitore singleton dei servizi a runtime
    │   │   ├── dependencies.py       # Factory FastAPI per l'injection nei router
    │   │   └── lifespan.py           # Startup e shutdown dell'app
    │   │
    │   ├── services/
    │   │   └── _service.py           # Classe base astratta per tutti i Service
    │   │
    │   ├── agents/                   # Chiamate verso LLM: ClaudeAgent, cache semantica Redis
    │   │
    │   ├── embeddings/               # Conversione testo → vettore (adapter puro)
    │   │   ├── embedding_provider.py             # Interfaccia EmbeddingProvider
    │   │   ├── huggingface_embedding_provider.py # Modello locale (sentence-transformers)
    │   │   ├── download_model.py                 # Scarica il modello prima dell'avvio
    │   │   └── naming.py                         # Nome di collection/indice per modello
    │   │
    │   ├── chunking/                 # Strategie di divisione del testo
    │   │   ├── flat_window_chunking_strategy.py  # Finestra di frasi (txt, pdf, docx)
    │   │   └── markdown_chunking_strategy.py     # Per titoli (.md)
    │   │
    │   ├── loggers/
    │   │   ├── logger.py             # Factory del logger Python standard
    │   │   └── middleware_logger.py  # Middleware HTTP: logga ogni richiesta con timing
    │   │
    │   ├── configs/
    │   │   ├── gunicorn_config.py    # Configurazione Gunicorn via pydantic-settings
    │   │   ├── guardrail_config.py   # Config per guardrail (enable/disable)
    │   │   ├── anthropic_config.py   # Config SDK Anthropic (api_key, model, max_tokens)
    │   │   ├── chroma_config.py      # Config ChromaDB HTTP client (host, port, collection)
    │   │   ├── langsmith_config.py   # Config LangSmith tracing (project, run_name, tags)
    │   │   ├── redis_config.py       # Config Redis semantic cache (host, port, ttl, threshold)
    │   │   ├── embedding_config.py   # Modello di embedding, device, batch (EMBEDDING_*)
    │   │   ├── chunking_config.py    # Dimensioni dei chunk (CHUNKING_*)
    │   │   └── new_session_messagge_config.py  # Config di esempio del template
    │   │
    │   ├── clients/
    │   │   └── generic_rest_client/  # Client HTTP asincrono/sincrono riutilizzabile
    │   │       ├── rest_clients/
    │   │       │   ├── async_rest_client.py  # Client asincrono con httpx
    │   │       │   └── sync_rest_client.py   # Client sincrono
    │   │       └── rest_client_core/
    │   │           ├── models.py     # HttpMethod enum, TypeVar T
    │   │           ├── exceptions.py # HTTPError, TimeoutError, ConnectionError, ecc.
    │   │           └── utils.py      # build_request, validate_response, build_url, ecc.
    │   │
    │   ├── routers/
    │   │   └── health_router.py      # GET /health — sempre presente
    │   │
    │   ├── responses/
    │   │   └── health_response.py    # HealthResponse (Pydantic)
    │   │
    │   ├── enums/
    │   │   └── health_status_enum.py # HealthStatusEnum: PASS | WARN | FAIL
    │   │
    │   └── exceptions/               # Eccezioni infrastrutturali riutilizzabili
    │
    └── core/                         # DOMINIO — qui scrivi la logica di business
        ├── services/                 # I Service (@service): DocumentLoader, Chunker, Ingest, Query
        ├── entities/                 # Oggetti di dominio interni: Document, Chunk
        ├── models/                   # Modelli Pydantic (contratto API)
        ├── requests/                 # Pydantic models per le request HTTP in entrata
        ├── responses/                # Pydantic models per le response HTTP in uscita
        ├── routers/                  # APIRouter FastAPI (endpoint HTTP)
        ├── mappers/                  # Conversione tra livelli: request -> model -> response
        └── repositories/             # Accesso al VectorStore persistente
```

### Regola d'oro sulla struttura

| Cartella | Scopo | Quando la tocchi |
|---|---|---|
| `src/common/` | Infrastruttura condivisa | Solo per aggiungere infrastruttura (agents, embeddings, clients, ecc.) |
| `src/core/` | Logica di business | Qui implementi la logica RAG |

---

## Il cuore del framework: src/common/

`src/common/` è il **motore** dell'applicazione. Non contiene logica di business, ma tutto
ciò che è necessario per far partire qualsiasi microservizio. I quattro file in `common/core/`
lavorano insieme in sequenza durante l'avvio dell'app:

```
service_registry.py  →  dependency_resolver.py  →  app_context.py  →  lifespan.py
    (registra)               (istanzia)              (conserva)          (coordina)
```

---

## Il decoratore @service e il Service Registry

**File**: `src/common/core/service_registry.py`

### Cos'è

`@service` è un **decoratore di classe** che aggiunge la classe a un registro globale
(`SERVICE_REGISTRY`). È il meccanismo con cui il framework sa quali classi esistono e deve
istanziare all'avvio.

```python
# service_registry.py — codice completo
SERVICE_REGISTRY: List[Dict[str, Any]] = []

def service(_cls=None, *, as_type=None):
    def wrapper(cls):
        key = as_type if as_type is not None else cls
        logger.debug(f"Registering service: {cls.__name__} as {key.__name__}")
        SERVICE_REGISTRY.append({"class": cls, "key": key})
        return cls

    if _cls is None:
        return wrapper     # usato come @service(as_type=InterfaceTipo)
    return wrapper(_cls)   # usato come @service
```

### Come si usa

**Caso base** — la classe si registra con se stessa come chiave di ricerca:

```python
from src.common.core import service
from src.common.services import _Service

@service
class RagService(_Service):
    def __init__(self):
        ...
```

**Con interfaccia** — utile per invertire la dipendenza su un tipo astratto:

```python
from abc import ABC

class AbstractRagService(ABC):
    ...

@service(as_type=AbstractRagService)
class RagServiceImpl(_Service, AbstractRagService):
    def __init__(self):
        ...
# Chi dichiara AbstractRagService nel costruttore riceverà un'istanza di RagServiceImpl
```

### Quando viene eseguito

Il decoratore viene eseguito da Python al momento dell'**import del modulo**.
Perché il servizio venga registrato prima che l'app parta, il suo modulo deve essere
importato (direttamente o via `__init__.py`) prima che `lifespan()` venga chiamato da FastAPI.

**Regola pratica**: esporta sempre i servizi dall'`__init__.py` di `src/core/services/`:

```python
# src/core/services/__init__.py
from .rag_service import RagService    # questo import esegue @service
```

---

## Il sistema di Dependency Injection automatica

**File**: `src/common/core/dependency_resolver.py`

### Come funziona

Il resolver legge il `SERVICE_REGISTRY` e istanzia tutti i servizi **rispettando
automaticamente l'ordine delle dipendenze**. Non usa reflection magica: legge la **firma
di `__init__`** di ogni classe e risolve ogni parametro con annotazione di tipo presente
nel registro.

```python
# dependency_resolver.py — logica semplificata
def resolve_dependencies() -> List[Any]:
    instantiated: Dict[Type, Any] = {}
    service_map = {item["key"]: item["class"] for item in SERVICE_REGISTRY}

    def _resolve(key: Type) -> Any:
        if key in instantiated:
            return instantiated[key]          # gia' creato: restituisci singleton

        cls_to_build = service_map[key]
        dependencies = {}

        for param in inspect.signature(cls_to_build.__init__).parameters.values():
            if param.name == "self":
                continue
            param_type = param.annotation
            if get_origin(param_type) is Annotated:  # supporta Annotated[T, ...]
                param_type = get_args(param_type)[0]
            if param_type in service_map:
                dependencies[param.name] = _resolve(param_type)  # ricorsione

        instance = cls_to_build(**dependencies)
        instantiated[key] = instance
        return instance

    for key in service_map:
        _resolve(key)
    return list(instantiated.values())
```

### Esempio pratico con dipendenze a cascata

```python
@service
class EmbeddingClient(_Service):
    def __init__(self):                                      # nessuna dipendenza
        self.model = OpenAIEmbeddings(...)

@service
class VectorStore(_Service):
    def __init__(self, embedding_client: EmbeddingClient):   # dipende da EmbeddingClient
        self.store = Chroma(embedding_function=embedding_client.model)

@service
class RagService(_Service):
    def __init__(self, vector_store: VectorStore):           # dipende da VectorStore
        self.vector_store = vector_store
```

Il resolver istanzierà in automatico: `EmbeddingClient` -> `VectorStore` -> `RagService`,
passando le istanze già create. **Nessuna configurazione manuale** del grafo.

> Nota: supporta `Annotated[MyService, ...]` di Python — i type hint con `Annotated`
> vengono estratti e risolti correttamente, compatibile con lo stile FastAPI.

---

## AppContext — il contenitore dei servizi a runtime

**File**: `src/common/core/app_context.py`

### Cos'è

`AppContext` è un **singleton** che conserva tutte le istanze dei servizi durante il ciclo
di vita dell'app. È il punto centrale da cui i router FastAPI recuperano i servizi tramite
il sistema `Depends`.

```python
class AppContext:
    _instance: Optional["AppContext"] = None

    def __init__(self, services: Iterable[Any]):
        self._services_list = list(services)
        self._services_map = {type(svc): svc for svc in self._services_list}
        AppContext._instance = self            # si registra come singleton

    @classmethod
    def current(cls) -> "AppContext":
        """Accedi all'AppContext globale da qualsiasi punto del codice."""
        return cls._instance

    def get(self, component_type: Type[T]) -> T:
        """Recupera un'istanza di servizio per tipo."""
        component = self._services_map.get(component_type)
        if component is None:
            raise ValueError(f"Component of type '{component_type.__name__}' not found")
        return component
```

### Hook del ciclo di vita

Dopo che tutti i servizi sono stati istanziati, `AppContext` chiama due hook su ogni servizio
(se la sottoclasse li implementa — duck typing):

```python
async def post_construct(self):
    """Chiamato una volta, dopo la creazione di tutti i servizi."""
    for svc in self._services_list:
        if hasattr(svc, "post_construct"):
            await svc.post_construct()

async def shutdown(self):
    """Chiamato allo spegnimento, in ordine INVERSO rispetto alla creazione."""
    for svc in reversed(self._services_list):
        if hasattr(svc, "shutdown"):
            await svc.shutdown()
        elif hasattr(svc, "close"):
            await svc.close()
```

Implementa `post_construct` per risorse asincrone da aprire, e `shutdown` per chiuderle:

```python
@service
class DatabaseService(_Service):

    async def post_construct(self):
        self.pool = await asyncpg.create_pool(dsn=settings.db_url)
        self.logger.info("Database pool initialized.")

    async def shutdown(self):
        await self.pool.close()
        self.logger.info("Database pool closed.")
```

---

## Lo script lifespan — startup e shutdown

**File**: `src/common/core/lifespan.py`

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # STARTUP
    logger.debug("Loading application context")

    instantiated_services = resolve_dependencies()
    app.state.app_context = AppContext(services=instantiated_services)

    logger.debug("Running post_construct of services in AppContext...")
    await app.state.app_context.post_construct()
    logger.debug("Post-configuration services initialized.")

    yield  # <- l'app e' viva e risponde alle richieste HTTP

    # SHUTDOWN
    logger.debug("Shutting down application")
    await app.state.app_context.shutdown()
    logger.debug("Application shutted down successfully")
```

### Collegamento all'app

In `src/app.py`, `lifespan` viene passato direttamente a FastAPI:

```python
from fastapi import FastAPI
from src.common.core import lifespan
from src.core.routers import __all__ as core_routers

app = FastAPI(lifespan=lifespan)

for router in core_routers:
    app.include_router(router)
```

### Perché lifespan invece degli event handler classici

FastAPI consiglia il pattern `lifespan` (context manager asincrono) perché:
- Gestisce startup e shutdown in un unico blocco coeso
- È testabile con `TestClient` senza avviare un server reale
- Garantisce il cleanup anche in caso di errori durante lo startup

---

## La classe base _Service

**File**: `src/common/services/_service.py`

Tutti i servizi di dominio **devono** ereditare da `_Service`. Fornisce:

1. **Logger automatico** come attributo di classe, configurato con il nome del modulo
2. **Decoratore `_log_and_handle_errors`** per logging strutturato e tracciamento eccezioni

```python
class _Service(ABC):
    logger = get_logger(__name__)

    @staticmethod
    def _log_and_handle_errors(func):
        """
        Applica ai metodi business-critical per:
        - loggare inizio e fine dell'esecuzione (con nome classe + metodo)
        - catturare le eccezioni, loggarle con traceback completo, e rilanciarle
        """
        @functools.wraps(func)
        async def wrapper(self, *args, **kwargs):
            self.logger.info(
                f"Esecuzione Service: {self.__class__.__name__}.{func.__name__}"
            )
            try:
                result = await func(self, *args, **kwargs)
                self.logger.info(
                    f"Metodo {self.__class__.__name__}.{func.__name__} completato."
                )
                return result
            except Exception as e:
                self.logger.exception(
                    f"Errore durante l'esecuzione di "
                    f"{self.__class__.__name__}.{func.__name__}: {e}"
                )
                raise   # sempre rilanciato: il router decide come rispondere
        return wrapper
```

Uso nel tuo servizio:

```python
@service
class RagService(_Service):

    @_Service._log_and_handle_errors   # applica a ogni metodo business-critical
    async def search(self, query: str) -> list[str]:
        # ogni eccezione viene loggata con stack trace e rilanciata
        return results
```

---

## Come aggiungere un endpoint al prototipo RAG

Segui questi passi in ordine. Ogni passo ha un posto preciso nella struttura.
I nomi delle classi negli esempi sono generici — sostituiscili con i nomi RAG reali (es. `QueryRequest`, `RagService`, `IngestRouter`).

---

### Step 1 — Definisci il modello di dominio

**`src/core/models/my_model.py`**

Il modello rappresenta il concetto di dominio. È il centro attorno a cui ruota tutta la
logica di business. Non è la request HTTP né la response HTTP: quelle sono separate.

```python
from pydantic import BaseModel

class Message(BaseModel):
    content: str
    session_id: str
    timestamp: float | None = None
```

---

### Step 2 — Definisci Request e Response HTTP

**`src/core/requests/message_request.py`**

```python
from pydantic import BaseModel

class MessageRequest(BaseModel):
    message: str
    session_id: str
```

**`src/core/responses/message_response.py`**

```python
from pydantic import BaseModel

class MessageResponse(BaseModel):
    reply: str
    session_id: str
```

> **Perché separare Request/Response dal modello di dominio?**
> Il contratto HTTP può cambiare senza toccare la logica interna, e viceversa.
> Il modello di dominio è stabile; la struttura delle API può evolvere liberamente.

---

### Step 3 — Crea il Mapper

**`src/core/mappers/message_mapper.py`**

Il Mapper converte tra i livelli: `Request -> Model -> Response`.
Non contiene logica di business: solo trasformazioni strutturali.

```python
from src.core.models.my_model import Message
from src.core.requests.message_request import MessageRequest
from src.core.responses.message_response import MessageResponse

class MessageMapper:

    @staticmethod
    def from_request_to_model(req: MessageRequest) -> Message:
        return Message(content=req.message, session_id=req.session_id)

    @staticmethod
    def from_model_to_response(model: Message) -> MessageResponse:
        return MessageResponse(reply=model.content, session_id=model.session_id)
```

---

### Step 4 — Scrivi il Service (il cuore delle operazioni)

**`src/core/services/message_service.py`**

Il Service è **il cuore della logica di business**. Riceve modelli di dominio, li elabora,
e restituisce modelli di dominio. Non sa nulla di HTTP, router o request.

```python
from src.common.core import service
from src.common.services import _Service
from src.core.models.my_model import Message

@service                             # obbligatorio: registra nel Service Registry
class MessageService(_Service):      # obbligatorio: eredita da _Service

    def __init__(self):
        # Dichiara le dipendenze come parametri con type hint.
        # Il resolver le inietta automaticamente.
        pass

    async def post_construct(self):
        """Opzionale: inizializzazione asincrona dopo che tutti i servizi esistono."""
        self.logger.info("MessageService pronto.")

    @_Service._log_and_handle_errors
    async def process_message(self, message: Message) -> Message:
        # tutta la logica di business va qui
        message.content = f"Echo: {message.content}"
        return message

    async def shutdown(self):
        """Opzionale: cleanup risorse allo spegnimento."""
        pass
```

---

### Step 5 — Crea il Router (endpoint HTTP)

**`src/core/routers/messages_router.py`**

Il router riceve la request HTTP, converte in modello di dominio, delega al Service,
converte il risultato in response HTTP.

```python
from typing import Annotated
from fastapi import APIRouter, Depends
from src.common.core import provider_for
from src.core.mappers.message_mapper import MessageMapper
from src.core.requests.message_request import MessageRequest
from src.core.responses.message_response import MessageResponse
from src.core.services.message_service import MessageService

messages_router = APIRouter(prefix="/messages")

@messages_router.post("", response_model=MessageResponse)
async def new_message(
    message_service: Annotated[MessageService, Depends(provider_for(MessageService))],
    message_request: MessageRequest
) -> MessageResponse:
    model = MessageMapper.from_request_to_model(message_request)
    model = await message_service.process_message(model)
    return MessageMapper.from_model_to_response(model)
```

**Come funziona `provider_for`?**

`provider_for(MessageService)` e' una factory che restituisce una funzione compatibile con
`Depends` di FastAPI. A ogni richiesta, essa recupera dall'`AppContext` l'istanza singleton
di `MessageService`.

```python
# src/common/core/dependencies.py — estratto
def provider_for(component_type: Type[T]) -> Callable[..., T]:
    def get_component(context: AppContext = Depends(get_app_context)) -> T:
        return context.get(component_type)
    return get_component
```

---

### Step 6 — Registra il Router

**`src/core/routers/__init__.py`**

```python
from .messages_router import messages_router

__all__ = [messages_router]
```

`src/app.py` importa automaticamente `__all__` da `src/core/routers/__init__.py` e registra
tutti i router. Non serve altro.

---

### Step 7 — Assicurati che i servizi vengano importati

Il decoratore `@service` funziona solo se il modulo viene importato prima dell'avvio.
Aggiungi l'import nell'`__init__.py` di `src/core/services/`:

**`src/core/services/__init__.py`**

```python
from .message_service import MessageService

__all__ = [MessageService]
```

Questo garantisce che `@service` venga eseguito (e la classe registrata in `SERVICE_REGISTRY`)
prima che `lifespan()` venga chiamato da FastAPI.

---

## Il client HTTP generico

**File**: `src/common/clients/generic_rest_client/`

Per comunicare con un altro microservizio, crea un client registrato come servizio:

```python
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

Il client gestisce automaticamente:
- Serializzazione/deserializzazione JSON <-> modelli Pydantic
- Timeout configurabile
- Errori HTTP tipizzati: `HTTPError`, `TimeoutError`, `ConnectionError`, `ResponseParseError`
- Streaming SSE (via `send_streaming_request`)
- Upload multipart

---

## Configurazione e variabili d'ambiente

Le configurazioni usano `pydantic-settings` con `BaseSettings`. Le variabili d'ambiente
vengono lette automaticamente in base al prefisso configurato nel `model_config`.

```python
# Esempio: src/common/configs/gunicorn_config.py
from pydantic_settings import BaseSettings, SettingsConfigDict

class GunicornSettings(BaseSettings):
    bind: str = "0.0.0.0:8002"    # override con: GUNICORN_BIND=0.0.0.0:8080
    workers: int = 1               # override con: GUNICORN_WORKERS=4
    loglevel: str = "info"         # override con: GUNICORN_LOGLEVEL=debug
    timeout: int = 120
    worker_class: str = "uvicorn.workers.UvicornWorker"
    max_requests: int = 0          # nessun riciclo: ricaricherebbe il modello di embedding
    max_requests_jitter: int = 50

    model_config = SettingsConfigDict(env_prefix="GUNICORN_", case_sensitive=False)

settings = GunicornSettings()
globals().update(settings.model_dump())   # rende le variabili leggibili da Gunicorn
```

Le variabili possono essere impostate in `config.env` nella root o come variabili d'ambiente
di sistema. Crea configurazioni specifiche del tuo microservizio seguendo lo stesso pattern.

---

## Avvio dell'applicazione

### Sviluppo locale

Richiede **Python 3.13**, fissato in `.python-version` (come l'immagine Docker). Con Python 3.14
`uv sync` fallisce perché la versione di `spacy` nel lockfile non ha wheel `cp314`.

```bash
uv sync                  # crea .venv e installa le dipendenze
source .venv/bin/activate
```

```bash
# Con uvicorn direttamente (reload automatico); servono ChromaDB e Redis avviati
set -a; source config.env; set +a     # alcune impostazioni (Anthropic, Redis) si leggono solo dall'ambiente
uv run uvicorn src.app:app --reload --port 8002
```

### Test

```bash
uv run --with pytest python -m pytest
```

I test stanno in `tests/`. `pytest` non è tra le dipendenze del progetto: `--with` lo aggiunge
solo per l'esecuzione.

### Produzione (Linux/macOS)

```bash
gunicorn src.app:app -c python:src.common.configs.gunicorn_config
```

### Docker Compose

Il `docker-compose.yml` include tre servizi:

| Servizio | Image | Porta | Scopo |
|---|---|---|---|
| `chromadb` | `chromadb/chroma:latest` | `8100` (host) | VectorStore persistente |
| `redis` | `redis/redis-stack:latest` | `6379`, `8001` (interfaccia web) | Semantic cache LLM (RediSearch) |
| `app` | build locale | `8002` | Microservizio RAG FastAPI |

```bash
docker compose up --build      # oppure: podman compose up -d --build
```

All'avvio il container `app` scarica il modello di embedding (volume `hf_cache`, quindi solo la
prima volta) e poi avvia Gunicorn con un solo worker. Con `BAAI/bge-m3` la macchina virtuale
dei container richiede circa 8 GiB:

```bash
podman machine stop && podman machine set --memory 8192 && podman machine start
```

### Embedding locale

Gli embedding sono calcolati in locale da `HuggingFaceEmbeddingProvider`
(`sentence-transformers`, solo vettori dense normalizzati).

| Variabile | Default | Significato |
|---|---|---|
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | nome del repository Hugging Face |
| `EMBEDDING_DEVICE` | `auto` | `auto`, `cpu`, `mps`, `cuda` |
| `EMBEDDING_BATCH_SIZE` | `8` | testi per batch |
| `HF_TOKEN` | — | opzionale, per modelli ad accesso limitato |

Per cambiare modello: modificare `EMBEDDING_MODEL`, ricreare il container e richiamare `/ingest`.
Ogni modello ha la propria collection Chroma (`<CHROMA_COLLECTION_NAME>__<modello>-<hash>`) e il
proprio indice di cache Redis; i dati dei modelli precedenti non vengono cancellati.
Non sono supportati modelli che richiedono `trust_remote_code` o prefissi per query e documenti.
Se Hugging Face non è raggiungibile si usa la copia in cache. La scrittura nella cache semantica
avviene in un thread (`ThreadedRedisSemanticCache`) per non bloccare il server.
La cache confronta l'intero prompt (contesto e domanda), quindi domande diverse sugli stessi
documenti risultano molto vicine: `REDIS_SCORE_THRESHOLD` è `0.01`. Il margine è ridotto
(con `bge-m3` misurato un minimo di 0,0104 tra domande diverse): rimisurare se cambiano modello
o documenti.
Fuori dal container il download si può anticipare con
`uv run python -m src.common.embeddings.download_model`.

### Health check

```
GET /health
200 OK  {"status": "pass"}
```

---

## Flussi RAG end-to-end

### Flusso di ingestione (`POST /ingest`)

```
HTTP Request  { file_path: "./docs" }    # file singolo o cartella; formati: .txt, .md, .pdf, .docx
     |
     v
IngestRouter  (src/core/routers/)
     |  Depends(provider_for(IngestService))
     v
IngestMapper.from_request_to_entity()
     |  converte IngestRequest -> Document (Entity, source_path = file o cartella)
     v
IngestService  (src/core/services/)
     |  per ogni file trovato da DocumentLoaderService:
     |  1. carica via langchain-community (TextLoader / PyMuPDFLoader /
     |     UnstructuredMarkdownLoader / UnstructuredWordDocumentLoader)
     |     → un Document per file (pagine PDF concatenate)
     |     se content_hash coincide con quello salvato → file saltato (skipped: true)
     |  2. spezza in Chunk via ChunkerService — due strategie per formato:
     |       .md → MarkdownChunkingStrategy (structure-aware: heading+corpo, min/max size)
     |       .txt/.pdf/.docx → FlatWindowChunkingStrategy (sentence-aware sliding window)
     |       max in caratteri, overlap in frasi (ridotto se non ci sta);
     |       le frasi più lunghe del max sono spezzate su spazi, senza overlap
     |  3. chiama EmbeddingProvider (src/common/embeddings/) per ogni Chunk
     |  4. cancella i vecchi chunk del documento e persiste quelli nuovi
     |     (chunk + vettori + metadati) via VectorStoreRepository
     v
IngestMapper.from_entity_to_response()
     |
     v
HTTP Response  { "status": "ok", "total_chunks": 55,
               "documents": [{"filename": "doc.pdf", "chunks_count": 55, "skipped": false}] }
```

**Reingestione.** `document_id` è l'MD5 del percorso del file; `content_hash` è lo SHA-256 di
contenuto, strategia di chunking, relativi parametri e `_CHUNKING_VERSION` (in
`chunker_service.py`, da incrementare quando cambia il codice di una strategia). Ogni chunk salva
nei metadati `document_id`, `index` e `content_hash`. Limiti: i file rimossi dal disco restano
nella collection e lo stesso file indicato con percorsi diversi viene duplicato. Dopo un cambio
di modello di embedding si usa un'altra collection: basta richiamare `/ingest`.

### Flusso di query (`POST /query`)

```
HTTP Request  { question: "Qual è la politica di rimborso?" }
     |
     v
QueryRouter  (src/core/routers/)
     |  Depends(provider_for(QueryService))
     v
QueryMapper.from_request_to_model()
     |  converte QueryRequest -> QueryModel
     v
QueryService  (src/core/services/)
     |  1. chiama EmbeddingProvider per vettorizzare la domanda
     |  2. chiama VectorStoreRepository.search() per i chunk più rilevanti
     |  3. compone il prompt con i chunk recuperati
     |  4. chiama l'LLM via ClaudeAgent (src/common/agents/)
     |     → la chiamata passa prima per la Redis semantic cache (se REDIS_CACHE_ENABLE=true):
     |       se una domanda semanticamente simile è già in cache, la risposta viene
     |       restituita direttamente da Redis senza invocare Anthropic
     |     → ogni run LangSmith riceve il tag `cache-hit` o `cache-miss` per filtrare
     |       facilmente le risposte da cache vs LLM nella dashboard LangSmith
     |  5. restituisce la risposta come QueryModel
     v
QueryMapper.from_model_to_response()
     |
     v
HTTP Response  { answer: "...", sources: [...] }
```

### Layer coinvolti per ciascun flusso

| Layer | Ingest | Query |
|---|---|---|
| Entity (`Document`, `Chunk`) | ✓ | ✓ (lettura) |
| Repository (`VectorStoreRepository`) | scrittura | lettura |
| `src/common/embeddings/` | ✓ | ✓ |
| `src/common/agents/` | — | ✓ |

---

## Convenzioni

| Regola | Motivazione |
|---|---|
| I **Service** vanno in `src/core/services/` | Separazione netta dominio/infrastruttura |
| I **modelli Pydantic di dominio** vanno in `src/core/models/` | Sono il centro della logica |
| **Request/Response HTTP** separati in `requests/` e `responses/` | Isolano il contratto HTTP dal dominio |
| Ogni Service **deve** ereditare da `_Service` | Garantisce logger e comportamento standard |
| Ogni Service **deve** avere `@service` | Senza il decoratore il DI non lo vede mai |
| Le dipendenze tra servizi si dichiarano **nel costruttore** con type hint | Il resolver le legge via `inspect` |
| `src/common/` non contiene logica di business | E' infrastruttura condivisa |
| Un Router **non** chiama mai direttamente la logica — delega sempre al Service | Separation of concerns |
| I metodi business-critical usano `@_Service._log_and_handle_errors` | Tracciabilita' uniforme |

---

## Flussi end-to-end

### Flusso di una richiesta HTTP

```
HTTP Request
     |
     v
APIRouter  (src/core/routers/)
     |  Depends(provider_for(MyService)) -> AppContext.get(MyService) -> istanza singleton
     |
     v
Mapper.from_request_to_model()
     |  converte la Request Pydantic in un modello di dominio
     |
     v
Service  (src/core/services/)
     |  tutta la logica di business
     |  puo' usare altri Service iniettati nel costruttore
     |
     v
Mapper.from_model_to_response()
     |  converte il modello di dominio nella Response Pydantic
     |
     v
HTTP Response  (serializzata e validata da FastAPI tramite response_model)
```

### Flusso di avvio dell'applicazione

```
Python importa i moduli
     |  @service esegue e registra ogni classe in SERVICE_REGISTRY
     v
FastAPI chiama lifespan()
     |
     +-- resolve_dependencies()
     |     legge SERVICE_REGISTRY
     |     ispeziona __init__ di ogni classe per trovare dipendenze (type hint)
     |     istanzia in ordine topologico: prima le foglie, poi chi dipende da loro
     |     rileva dipendenze circolari e lancia RuntimeError
     |
     +-- AppContext(services=istanze)
     |     crea la mappa { tipo -> istanza singleton }
     |     si imposta come singleton globale (AppContext._instance)
     |
     +-- AppContext.post_construct()
           chiama post_construct() su ogni servizio che lo implementa
           (connessioni DB, caricamento indici, warm-up modelli, ecc.)

App pronta -> risponde alle richieste HTTP

... (ciclo di vita dell'app) ...

SIGTERM ricevuto
     |
     +-- AppContext.shutdown()
           chiama shutdown() in ordine INVERSO rispetto alla creazione
           (chi e' stato creato per ultimo viene spento per primo)
```

---

## Evaluation

> Guida completa, con il ciclo di valutazione passo per passo: [`eval/README.md`](eval/README.md).

Il modulo `eval/` implementa un harness di valutazione offline (batch) che testa il sistema RAG come black box tramite chiamate HTTP, calcola le metriche RAGAS e registra i risultati come **esperimenti su LangSmith**.

### Prerequisiti

1. Avviare lo stack RAG completo:
   ```bash
   podman-compose up -d
   # oppure
   docker compose up -d
   ```
2. Installare le dipendenze eval (non incluse nel container di produzione). La valutazione carica
   sull'host lo stesso modello di embedding (`EMBEDDING_MODEL`):
   ```bash
   uv sync --group eval
   ```

### Esecuzione base

```bash
uv run --group eval python -m eval --dataset eval/datasets/golden.jsonl --target http://localhost:8002
```

### Metriche calcolate

| Metrica | Descrizione |
|---|---|
| `faithfulness` | La risposta è fedele ai contesti recuperati? |
| `context_precision` | I contesti recuperati sono rilevanti per la domanda? |
| `context_recall` | I contesti recuperati coprono la risposta attesa? |
| `answer_relevancy` | La risposta è pertinente alla domanda posta? |

Tutte le metriche sono calcolate da RAGAS usando un LLM-judge (default: `claude-sonnet-5-5` via
`ANTHROPIC_API_KEY`; si cambia con `--judge-model` o `EVAL_JUDGE_MODEL`, ed è indipendente da
`ANTHROPIC_MODEL`). Al giudice non viene inviato `temperature` e sono attivi i fallback lato
server in caso di rifiuto.

La valutazione termina con exit code `1` anche se una metrica non è calcolabile (`nan`) o se
qualche domanda non riceve risposta.

### Output

- **Console:** tabella con score per metrica, soglia configurata e stato PASS/FAIL; exit code `0` se superata, `1` se una soglia non è rispettata, una metrica non è calcolabile, una domanda non ha risposta o il salvataggio su LangSmith fallisce, `2` se la configurazione LangSmith è incompleta.
- **LangSmith (obbligatorio, `--no-langsmith` per escluderlo):**
  - il golden set viene sincronizzato in un **dataset** (`rag-eval-<nome file>`, es. `rag-eval-golden`): crea le domande nuove, aggiorna le risposte attese modificate, non cancella nulla;
  - ogni run crea un **esperimento** (`<--experiment-prefix>-<codice>`) con, per ogni domanda, risposta, fonti, un punteggio per ciascuna metrica e la latenza di `/query` (`latency_seconds`);
  - i metadati dell'esperimento (modello giudice, modello di embedding, modello dell'app, soglia della cache, numero di domande) permettono di confrontare due run affiancati dall'interfaccia.
  Richiede `LANGCHAIN_TRACING_V2=true` e `LANGCHAIN_API_KEY` (in `config.env`). Domande, risposte attese, risposte generate e fonti vengono inviate a LangSmith.

I run in LangSmith per le query normali sono filtrabili per tag `cache-hit` / `cache-miss` per distinguere risposte da cache vs LLM.

### Integrazione CI

```bash
# Prerequisito: stack RAG in esecuzione
uv sync --group eval
python -m eval \
  --dataset eval/datasets/golden.jsonl \
  --target http://localhost:8002 \
  --min-faithfulness 0.7 \
  --min-context-precision 0.6 \
  --min-context-recall 0.6 \
  --min-answer-relevancy 0.7
# Exit code 0 = tutte le metriche sopra soglia; 1 = almeno una sotto soglia
```

Le soglie indicate sono orientative; calibrarle dopo la prima esecuzione sul corpus reale. L'exit code `1` scatta solo se `score < soglia - 0.02` (tolleranza per non-determinismo del judge).

### Parametri CLI completi

```
python -m eval
  [--dataset PATH]              default: eval/datasets/golden.jsonl
  [--target URL]                default: http://localhost:8002
  [--judge-model NOME]          default: EVAL_JUDGE_MODEL, altrimenti claude-sonnet-5-5
  [--sample N]                  campiona N righe casualmente dal dataset
  [--concurrency N]             default: 3 — chiamate HTTP parallele al RAG
  [--min-faithfulness F]        default: 0.0
  [--min-context-precision F]   default: 0.0
  [--min-context-recall F]      default: 0.0
  [--min-answer-relevancy F]    default: 0.0
  [--langsmith-dataset NOME]    default: rag-eval-<nome del file dataset>
  [--experiment-prefix PREFIX]  default: rag-eval
  [--no-langsmith]              solo tabella ed exit code, nessun dato inviato
```

### Golden set — ownership

`eval/datasets/golden.jsonl` contiene 17 domande sui documenti in `data/` (da `rag_questions.pdf`),
con risposte attese ricavate dai documenti e **da far validare al team / PO**. Va aggiornato quando
cambiano i documenti. `unanswerable.jsonl` raccoglie domande senza risposta nei documenti: le
metriche RAGAS non sono adatte a valutarle, quindi non fanno parte del golden set.

---

## Possibili evoluzioni

Questo capitolo raccoglie le direzioni di sviluppo future del prototipo. Non sono
implementate: sono proposte architetturali con l'indicazione di *dove* si innesterebbero
nella struttura esistente, così da mantenere invariata la regola d'oro (dominio in
`src/core/`, infrastruttura in `src/common/`).

### 1. Reranking dei chunk recuperati

**Problema.** Oggi il flusso di query (`POST /query`) recupera i top-k chunk per pura
similarità vettoriale (`VectorStoreRepository.search()`) e li passa direttamente all'LLM.
La similarità di embedding è un proxy grezzo della rilevanza: i primi *k* per distanza
coseno non sono necessariamente i *k* più utili a rispondere alla domanda.

**Proposta.** Introdurre uno stadio di **reranking** tra il retrieval e la composizione del
prompt: recuperare un set più ampio di candidati (es. top-30) e riordinarli con un modello
di reranking (cross-encoder tipo `bge-reranker`, oppure un servizio di rerank come Cohere
Rerank), tenendo solo i migliori *k* (es. top-5) come contesto finale.

**Dove si innesta.**
- Nuovo adapter di infrastruttura in `src/common/` (es. `src/common/rerankers/`), con
  un'interfaccia astratta `Reranker` e un'implementazione concreta, sullo stesso pattern di
  `EmbeddingProvider` (ABC + `@service(as_type=Reranker)`, iniettabile via DI).
- `QueryService.answer()` guadagna uno step: `search(top_k=N_ampio)` → `reranker.rerank(question, chunks)` → `[:k]` → prompt.
- Config dedicata `src/common/configs/reranker_config.py` (modello, `top_n_candidates`,
  `top_k_final`, enable/disable) sul pattern `pydantic-settings`.

**Misurabilità.** L'harness `eval/` esiste già: l'impatto del reranking si misura
confrontando `context_precision` / `context_recall` con e senza rerank sullo stesso golden
set.

### 2. Metadata dei documenti

**Problema.** Il `Chunk` porta con sé metadati minimi (`document_id`, `index`, filename). Non
è possibile filtrare il retrieval per attributo (es. "cerca solo nella policy HR", "solo
documenti dopo il 2024") né arricchire la risposta con provenienza strutturata.

**Proposta.** Un **meccanismo di metadata** end-to-end:
- estrazione/assegnazione di metadati in fase di ingest (source, tipo documento, data,
  sezione, lingua, tag applicativi);
- persistenza dei metadati accanto ai vettori (ChromaDB supporta già i `metadatas`, oggi
  usati in modo minimale);
- **retrieval con filtro** per metadati (metadata filtering / pre-filtering) in
  `VectorStoreRepository.search()`, esposto come parametro opzionale della query.

**Dove si innesta.**
- Arricchire l'entità `Chunk` (`src/core/entities/`) e la logica di `IngestService` per
  popolare i metadati durante il chunking.
- Estendere `VectorStoreRepository.search()` con un argomento `where`/`filters` passato alla
  `collection.query(...)` di Chroma.
- Estendere `QueryRequest` (`src/core/requests/`) con filtri opzionali, mappati fino al
  Service dal `QueryMapper`.

**Attenzione.** I metadati vanno definiti come contratto stabile: cambiarli dopo l'ingest
richiede la re-indicizzazione del corpus. È correlato all'ownership del golden set (cap.
Evaluation): un cambio di schema metadati invalida le domande che filtrano su di essi.

### 3. Indici FAISS alternativi (IVF, HNSW)

**Problema.** Il VectorStore attuale è ChromaDB con ricerca esatta/di default. Su corpora
piccoli (5-10 documenti) va benissimo, ma non permette di studiare il trade-off
**accuratezza vs latenza vs memoria** tipico degli indici ANN (Approximate Nearest
Neighbor) al crescere del corpus.

**Proposta.** Introdurre [FAISS](https://github.com/facebookresearch/faiss) come backend
alternativo del VectorStore e **testare indici diversi** sullo stesso set di vettori:
- **`IndexFlat`** — ricerca esatta (baseline di riferimento per il recall).
- **IVF** (`IndexIVFFlat`) — partiziona lo spazio in celle (Voronoi) e cerca solo nelle più
  vicine: molto più veloce, recall regolabile con `nprobe`.
- **HNSW** (`IndexHNSWFlat`) — grafo navigabile gerarchico: ottimo compromesso
  latenza/recall, buono per query online, costo di memoria maggiore.

**Dove si innesta.**
- Il `VectorStoreRepository` è già l'unico punto di accesso al VectorStore. Astrarne
  l'interfaccia e affiancare a quella ChromaDB un'implementazione FAISS, selezionabile via
  env (`@service(None, as_type=...)`, come per `EmbeddingProvider`).
- Config `faiss_config.py` per tipo di indice (`flat` | `ivf` | `hnsw`) e i relativi
  iperparametri (`nlist`, `nprobe` per IVF; `M`, `efConstruction`, `efSearch` per HNSW).

**Misurabilità.** Anche qui l'harness `eval/` è lo strumento: si confrontano `context_recall`
(quanto l'indice approssimato perde rispetto al Flat esatto) e la latenza di `/query` tra le
tre configurazioni, per scegliere l'indice giusto in base alla dimensione target del corpus.

> **Nota trasversale.** Tutte e tre le evolutive sono progettate per essere *misurabili*
> con il modulo `eval/` già esistente: nessuna va promossa senza un confronto quantitativo
> sul golden set rispetto alla baseline attuale.
