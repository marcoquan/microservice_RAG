# Embedding locale da Hugging Face — documento di progetto

Data: 2026-12-05 · Stato: in attesa di approvazione

## Intento

Eliminare gli embedding GeAI e calcolarli localmente con un modello Hugging Face
(default `BAAI/bge-m3`). Per cambiare modello deve bastare scriverne il nome nella
configurazione e riavviare: l'app lo scarica e lo carica.

## Obiettivi e non obiettivi

**Obiettivi:** ingestione, query, cache semantica e valutazione usano lo stesso modello locale;
nessuna dipendenza da `pygeai`.

**Non obiettivi:** vettori sparse o ColBERT di bge-m3 (solo dense), modelli che richiedono
`trust_remote_code` o prefissi specifici per query e documenti, reranking, cambio dell'LLM.

**Fallimento anche se "funziona":** cambiare modello richiede di svuotare a mano Chroma o Redis;
il modello viene riscaricato a ogni ricreazione del container.

## Approcci considerati

| Approccio | Vantaggio | Costo | Esito |
|---|---|---|---|
| A. Modello dentro l'app, nel container | semplice, avvio invariato | VM Podman da circa 8 GiB, CPU | **scelto** |
| B. App sul Mac, Chroma e Redis nei container | GPU del Mac | app fuori dal container | scartato |
| C. Container separato per gli embedding | app leggera | un servizio in più, stessa memoria | scartato |

## Progetto

Le voci seguenti sono proposte mie, salvo l'approccio A e la configurabilità del modello.

### Configurazione

Nuovo `src/common/configs/embedding_config.py`, prefisso `EMBEDDING_`:

| Variabile | Default | Significato |
|---|---|---|
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | nome del repository Hugging Face |
| `EMBEDDING_DEVICE` | `auto` | `auto`, `cpu`, `mps`, `cuda` |
| `EMBEDDING_BATCH_SIZE` | `8` | testi per batch, limita la memoria |

`HF_TOKEN` resta opzionale, per i modelli ad accesso limitato. `EMBEDDING_PROVIDER` e le
variabili `GEAI_*` vengono rimosse.

### Componenti

- **`HuggingFaceEmbeddingProvider`** in `src/common/embeddings/`, registrato come
  `EmbeddingProvider`, basato su `sentence-transformers`. Carica il modello in
  `post_construct`, calcola in un thread separato per non bloccare l'event loop, normalizza
  i vettori.
- La selezione dinamica del provider in `embeddings/__init__.py` viene tolta: c'è una sola
  implementazione.
- Il ponte sync→async diventa `SyncLangchainEmbeddings`, usato da `ClaudeAgent` ed `eval/`.
- Rimossi: provider GeAI, `langchain_geai_embedding_provider.py`, `geai_emb_config.py`,
  dipendenza `pygeai`.

### Dati: una collection e un indice di cache per modello

Il nome della collection Chroma diventa `<CHROMA_COLLECTION_NAME>__<modello normalizzato>`,
con un hash breve se serve a rispettare i limiti di Chroma. Lo stesso criterio vale per
l'indice della cache Redis. Così modelli con dimensioni diverse non si scontrano, la
reingestione dopo un cambio di modello avviene da sé alla chiamata di `/ingest`, e tornando
al modello precedente i suoi dati ci sono ancora. `content_hash` non cambia.
I vecchi dati non vengono cancellati automaticamente.

### Avvio e container

- Il modello viene scaricato **prima** di avviare Gunicorn, con un comando dedicato nel
  `CMD` del `Dockerfile`: un primo download lungo durante lo startup rischia di superare
  `GUNICORN_TIMEOUT` (120 s).
- Cache Hugging Face in un volume `hf_cache`.
- `GUNICORN_WORKERS=1` e `GUNICORN_MAX_REQUESTS=0`: ogni worker caricherebbe una copia del
  modello, e il riciclo periodico lo ricaricherebbe.
- Healthcheck di `docker-compose.yml` corretti (oggi usano `wget`, assente nelle immagini),
  con `start_period` adeguato al download.
- `torch` e `sentence-transformers` tra le dipendenze principali; su Linux `torch` viene
  dall'indice solo CPU, per non includere le librerie CUDA.

### Azioni manuali

- Portare la VM a 8 GiB:
  `podman machine stop && podman machine set --memory 8192 && podman machine start`.
- Aggiornare `config.env` con le nuove variabili.

### Errori

Modello inesistente, non compatibile o download fallito: l'app non parte e il log riporta il
nome del modello e la causa. Nessun ripiego silenzioso su un altro modello.

## Rischi da verificare

- `REDIS_SCORE_THRESHOLD=0.2` è stato impostato con il modello precedente: con bge-m3 la
  cache potrebbe restituire risposte di domande diverse. Va misurato prima di tenerla attiva.
- Memoria e tempi di ingestione su CPU: da misurare nella VM ridimensionata.

## Criteri di accettazione

1. Con la configurazione predefinita, `/ingest` e `/query` funzionano nel container senza
   credenziali GeAI.
2. Cambiando solo `EMBEDDING_MODEL` e riavviando, il nuovo modello viene scaricato e usato
   senza errori di dimensione.
3. Dopo la ricreazione del container il modello non viene riscaricato.
4. I test automatici passano senza scaricare bge-m3.

## Lasciato a chi implementa

Struttura del comando di download, regola esatta di normalizzazione dei nomi, doppi di test.
