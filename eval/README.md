# eval — valutazione del RAG

Misura **quanto sono buone le risposte** dell'app, senza guardarne il codice: interroga `POST /query` come farebbe un utente e fa giudicare le risposte a un LLM (RAGAS). I risultati vanno su **LangSmith**, dove puoi confrontare un run con l'altro.

## Avvio rapido

```bash
uv run --group eval python -m eval
```

Con l'app avviata (`podman compose up -d`) e `config.env` completo. Il resto di questo documento spiega cosa succede e come usarlo per migliorare il sistema.

## Come funziona

```
eval/datasets/golden.jsonl ──sync──► dataset LangSmith "rag-eval-golden"
        │
        ▼
runner.py        POST /query per ogni domanda ──► risposta + fonti recuperate
        │
        ▼
evaluator.py     RAGAS: giudice Claude + embedding locale ──► 4 punteggi per domanda
        │
        ▼
__main__.py      tabella nel terminale + exit code
langsmith_store  esperimento su LangSmith (punteggi per domanda + metadati)
```

| File | Ruolo |
|---|---|
| `__main__.py` | opzioni da riga di comando, flusso completo, tabella |
| `dataset_io.py` | legge e valida il file `.jsonl` |
| `rag_client.py`, `runner.py` | chiamano `/query` (timeout 120 s, `--concurrency` richieste alla volta) |
| `evaluator.py` | costruisce il dataset RAGAS e calcola le metriche |
| `judge.py` | modello giudice (default `claude-sonnet-5-5`, senza `temperature`) |
| `gate.py` | decide se il run è superato (soglie, metriche mancanti, domande senza risposta) |
| `langsmith_store.py` | sincronizza il dataset, registra l'esperimento |
| `_ragas_compat.py` | aggira un import di Google Vertex AI che RAGAS richiede e che `langchain-community` non ha più; va tenuto |

## Le quattro metriche

Ogni domanda riceve un punteggio da 0 a 1 per metrica.

| Metrica | Cosa chiede al giudice | Se è bassa, guarda |
|---|---|---|
| `faithfulness` | ogni affermazione della risposta è supportata dalle fonti? | l'LLM inventa: prompt, modello |
| `context_precision` | le fonti recuperate sono pertinenti (e ben ordinate)? | ricerca, embedding, `top_k` |
| `context_recall` | le fonti contengono quanto serve per la risposta attesa? | chunking, `top_k`, embedding |
| `answer_relevancy` | la risposta risponde alla domanda? | prompt, modello |

`faithfulness` e `answer_relevancy` valutano la **generazione**; `context_precision` e `context_recall` valutano il **recupero**. Quando un punteggio è basso, capire a quale delle due metà appartiene dice dove intervenire.

## Prerequisiti

1. App e servizi avviati: `podman compose up -d` (app su `http://localhost:8002`).
2. Documenti indicizzati: chiama `POST /ingest` su `/app/data`. Il golden set è scritto sui documenti in `data/`.
3. `config.env` con `ANTHROPIC_API_KEY`, `LANGCHAIN_API_KEY` e `LANGCHAIN_TRACING_V2=true`. Se manca qualcosa il comando si ferma subito (exit `2`), prima di spendere chiamate.
4. Dipendenze: `uv sync --group eval`.

Sul Mac il comando carica anche il modello di embedding (`EMBEDDING_MODEL`) per `answer_relevancy`: alla prima volta lo scarica.

## Un ciclo di valutazione

Un ciclo risponde a una domanda: **questa modifica ha migliorato il sistema?** Cambia una sola cosa per volta, altrimenti non sai a cosa attribuire il risultato.

### 1. Prepara la misura

- Disattiva la cache semantica, altrimenti alcune risposte potrebbero venire da run precedenti: in `config.env` imposta `REDIS_CACHE_ENABLE=false`, poi `podman compose up -d --force-recreate app`.
- Verifica che i documenti siano indicizzati con la configurazione che vuoi misurare.
- Controlla che `golden.jsonl` sia aggiornato rispetto ai documenti.

### 2. Misura la situazione di partenza

Dai all'esperimento un nome che descrive la configurazione:

```bash
uv run --group eval python -m eval --experiment-prefix base-bge-m3
```

Conta qualche minuto per 17 domande. Il terminale stampa la tabella; l'esperimento compare su LangSmith.

### 3. Leggi il risultato

- **Tabella nel terminale:** le medie. Utile come colpo d'occhio.
- **Latenza:** il terminale stampa media e massimo di `/query`; su LangSmith ogni domanda ha il punteggio `latency_seconds` (secondi, attesa in coda inclusa con `--concurrency` > 1: per confronti usa lo stesso valore). Le colonne di latenza, token e costo che LangSmith mostra di suo restano a zero, perché l'esperimento riproduce risposte già ottenute.
- **LangSmith → Datasets → `rag-eval-golden` → Experiments → apri l'esperimento:** un punteggio per domanda. Ordina per metrica crescente e guarda **le domande peggiori**: una media di 0,85 può nascondere una domanda a 0,0. Apri la traccia per vedere risposta, fonti e punteggi.

### 4. Cambia una cosa

Esempi di modifiche e di cosa richiedono:

| Modifica | Come |
|---|---|
| Modello di embedding | `EMBEDDING_MODEL` in `config.env`, ricrea l'app, richiama `/ingest` (usa una collection nuova) |
| Chunking | `CHUNKING_*` in `config.env`, ricrea l'app, richiama `/ingest` (i file vengono reindicizzati) |
| Prompt o modello dell'app | modifica `claude_agent.py` o `ANTHROPIC_MODEL`, ricrea l'app |
| Soglia della cache | `REDIS_SCORE_THRESHOLD` (la cache va riattivata per misurarla) |

### 5. Rimisura con un nome nuovo

```bash
uv run --group eval python -m eval --experiment-prefix cambio-chunking-500
```

### 6. Confronta

In LangSmith, nella lista degli esperimenti del dataset, seleziona i due esperimenti e usa **Compare**: vedi le differenze domanda per domanda. I metadati (`judge_model`, `embedding_model`, `app_model`, `cache_score_threshold`) ricordano con quale configurazione è stato fatto ogni run.

### 7. Decidi

- Se la modifica migliora le metriche che ti interessano **senza peggiorare le altre**, tienila.
- Se no, annullala.
- Quando i numeri sono stabili, fissa le soglie (vedi sotto).

## Opzioni utili

```bash
# prova rapida su 2 domande
uv run --group eval python -m eval --sample 2 --concurrency 1

# senza LangSmith: solo tabella ed exit code, nessun dato esce
uv run --group eval python -m eval --no-langsmith

# soglie: exit code 1 se una metrica scende sotto
uv run --group eval python -m eval --min-faithfulness 0.7 --min-context-recall 0.6

# giudice diverso
uv run --group eval python -m eval --judge-model claude-opus-5-5
```

`--help` mostra l'elenco completo. Il giudice si può impostare anche con `EVAL_JUDGE_MODEL`; è volutamente indipendente da `ANTHROPIC_MODEL`.

## Exit code

| Codice | Significato |
|---|---|
| `0` | run completato e superato |
| `1` | una metrica sotto soglia (con tolleranza 0,02), una metrica non calcolabile, una domanda senza risposta o salvataggio su LangSmith fallito |
| `2` | configurazione LangSmith incompleta |

## Il golden set

`datasets/golden.jsonl`: una riga JSON per domanda.

```json
{"question": "How many PTO days are full-time employees entitled to in a calendar year?", "ground_truth": "Full-time employees are entitled to 18 PTO days per calendar year, accrued at 1.5 days per month."}
```

- Le **risposte attese vanno validate da una persona**: sono il metro di giudizio. Quelle attuali sono state ricavate dai documenti.
- Si sincronizza con LangSmith a ogni run: le domande nuove vengono create, le risposte attese cambiate vengono aggiornate, nulla viene cancellato. Per togliere una domanda dal dataset usa l'interfaccia di LangSmith.
- Aggiornalo quando cambiano i documenti indicizzati.
- Le domande che i documenti **non** coprono stanno in `datasets/unanswerable.jsonl`: le metriche RAGAS non sono adatte (una risposta "I don't know" prende punteggi bassi anche se è giusta), quindi non fanno parte del golden set.
- `test.jsonl` e `qna_test.json` sono file piccoli di prova.

## Limiti da conoscere

- **Il giudice non è deterministico:** due run identici possono differire di qualche centesimo. Per questo la tolleranza sulle soglie è 0,02. Con poche domande una singola risposta sposta molto la media.
- **Il giudice è un LLM:** può sbagliare. In caso di dubbio apri la traccia e leggi.
- **Cache semantica:** se attiva, le risposte possono venire da run precedenti e falsare il confronto.
- **`top_k`:** il client di valutazione non lo invia, quindi si usa il default dell'app (5).
- **Dati inviati a LangSmith:** domande, risposte attese, risposte generate e testi dei documenti recuperati. Con `--no-langsmith` non esce nulla, ma non hai storico.
- **Costo:** ogni run chiama Claude (giudice) per 4 metriche su ogni domanda, oltre alle risposte dell'app.

## Test

```bash
uv run --group eval --with pytest python -m pytest tests/test_eval_*.py
```

I test usano un finto client LangSmith e non fanno chiamate di rete.
