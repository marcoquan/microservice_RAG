# CLAUDE.md — Linee guida per questo progetto

## Cos'è questo progetto

Prototipo RAG (Retrieval-Augmented Generation) per Q&A su 5-10 documenti.

**Obiettivo globale:** costruire un sistema minimale con due soli flussi:
- **Ingestione** (`/ingest`): caricamento documenti, chunking, embedding e persistenza su disco
- **Query** (`/query`): recupero chunk rilevanti, chiamata LLM, risposta all'utente

L'architettura è rigida e convenzionale: ogni concetto ha un posto preciso.
Leggi il `README.md` per la mappa completa prima di qualsiasi intervento non banale.

---

## Architettura

Il progetto si basa sul pattern **Dependency Injection** implementato in Python puro tramite:

- `@service` — decoratore che registra le classi nel `SERVICE_REGISTRY`
- `dependency_resolver.py` — istanzia i servizi in ordine topologico leggendo i type hint di `__init__`
- `AppContext` — singleton che conserva le istanze a runtime
- `lifespan.py` — coordina startup e shutdown

### Struttura obbligatoria per ogni endpoint/funzionalità

Ogni feature **deve** seguire questa struttura, senza eccezioni:

| Layer | Dove | Scopo |
|---|---|---|
| **Entity** | `src/core/entities/` | Oggetti di dominio interni: `Document`, `Chunk` |
| **Model** | `src/core/models/` | Rappresentazione del dominio (contratto API) |
| **Request** | `src/core/requests/` | Contratto HTTP in entrata |
| **Response** | `src/core/responses/` | Contratto HTTP in uscita |
| **Mapper** | `src/core/mappers/` | Conversione tra i livelli (no logica di business) |
| **Repository** | `src/core/repositories/` | Accesso al VectorStore persistente — nessuna logica di business; eredita `_Repository[Connettore]` e ha `@service` |
| **Service** | `src/core/services/` | Logica di business (deve avere `@service` e ereditare `_Service`) |
| **Router** | `src/core/routers/` | Endpoint HTTP, delega sempre al Service |

### Infrastruttura comune (`src/common/`)

| Componente | Dove | Scopo |
|---|---|---|
| **Agents** | `src/common/agents/` | Chiamate verso LLM |
| **Embeddings** | `src/common/embeddings/` | Conversione testo → vettore (adapter puro) |
| **Connectors** | `src/common/connectors/` | Connessione a un datastore (ChromaDB, SQL, ...): eredita `_Connector`, ha `@service` |

---

## Regole di comportamento

### 1. Creazione di classi Python
Per creare qualsiasi nuova classe Python — Service, Mapper, Router, Model, Request, Response, Config, Client, Repository, Entity, Agent o classe astratta — usa **tassativamente** lo strumento `/python-class-creator`.
Non scrivere codice Python nuovo senza averlo prima invocato.

### 2. Contesto prima dei task complessi
Prima di iniziare un task complesso, l'unico file da leggere per il contesto è `README.md`.
Non scansionare l'intero repository se non esplicitamente richiesto dall'utente.

## 3. Istruzioni Operative per l'AI
- **Regola di Auto-Documentazione:** Ogni volta che implementi una nuova funzionalità, modifichi l'architettura del progetto, cambi le dipendenze o alteri la logica esistente, **DEVI** verificare in autonomia se queste modifiche impattano il `README.md`. Se sì, modificalo prima di dichiarare il task concluso.
- **Auto-Aggiornamento di CLAUDE.md:** Se durante il tuo lavoro aggiungi nuovi comandi di build/test, modifichi le convenzioni di codice o crei nuovi script, **DEVI** aggiornare contestualmente anche questo file (`CLAUDE.md`) per mantenere le tue stesse istruzioni sempre allineate alla realtà della repo.

---

## Comandi

```bash
uv sync                                   # installa le dipendenze (Python 3.13, vedi .python-version)
uv run --with pytest python -m pytest     # esegue i test in tests/
uv run --group eval --with pytest python -m pytest   # include i test di eval/ che richiedono RAGAS
uv run --group eval python -m eval        # valutazione RAGAS (app avviata; chiama l'API Anthropic e salva su LangSmith)
uv run python -m src.common.embeddings.download_model   # scarica il modello EMBEDDING_MODEL
```

---

## Convenzioni chiave

- Ogni Service **deve** ereditare da `_Service` e avere il decoratore `@service`
- Le dipendenze tra servizi si dichiarano nel costruttore con type hint — il resolver le inietta automaticamente
- I metodi business-critical usano `@_Service._log_and_handle_errors`
- `src/common/` è infrastruttura — non contiene logica di business
- Un Router non chiama mai logica direttamente — delega sempre al Service
- I Service vanno esportati dall'`__init__.py` di `src/core/services/` perché `@service` venga eseguito prima dell'avvio
- Il VectorStore è persistente su disco — nessun indice in memoria
- Se cambia l'architettura, aggiorna i grafici in `docs/diagrams/` (file `.excalidraw` da modificare su excalidraw.com, poi riesporta SVG e PNG) e il `README.md`
- Entity e Repository vivono in `src/core/` ma non contengono logica di business