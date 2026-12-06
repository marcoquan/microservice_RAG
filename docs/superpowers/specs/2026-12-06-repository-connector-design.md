# Repository generico e connettori — nota di progetto

Data: 2026-12-06 · Stato: approvato dall'utente

## Intento

`_Repository` (esempio inserito dall'utente) richiedeva sempre un `DatabaseConnector` SQL. Deve invece
funzionare con qualsiasi datastore (SQL o vector database) e il connettore di esempio deve diventare
quello per ChromaDB.

## Progetto (scelte dell'assistente, approvate)

- `_Connector` (ABC): contratto comune `post_construct`, `ping`, `close`.
- `ChromaConnector` (`@service`): crea il client Chroma, `get_collection(nome)`, `ping`, `close`.
- `_Repository[C]`: generico sul tipo di connettore. Ogni repository dichiara il connettore nel proprio
  `__init__` perché il resolver legge i type hint; `__init_subclass__` rifiuta subito un repository senza
  connettore dichiarato.
- `VectorStoreRepository` diventa `_Repository[ChromaConnector]` e riceve il connettore invece di creare
  il client.
- Il connettore SQL dell'utente (`database_connector.py`) resta dov'è, non importato: base per un futuro
  `SqlConnector(_Connector)`.

## Non obiettivi

Client Chroma asincrono, `/health` basato su `ping`, implementazione SQL.
