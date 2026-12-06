"""Scarica il modello configurato prima dell'avvio del server.

Uso: python -m src.common.embeddings.download_model
"""
from src.common.configs.embedding_config import settings
from src.common.embeddings.huggingface_embedding_provider import load_model


def main() -> None:
    # il caricamento scarica solo i file necessari; gli errori fanno uscire con codice != 0
    load_model(settings.model, "cpu")


if __name__ == "__main__":
    main()
