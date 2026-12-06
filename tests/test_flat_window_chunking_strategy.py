from src.common.chunking import FlatWindowChunkingStrategy

LONG_SENTENCE = "parola " * 8 + "fine."


def test_overlap_repeats_last_sentence_in_next_chunk():
    strategy = FlatWindowChunkingStrategy(max_chunk_size=35, chunk_overlap=1)

    chunks = strategy.split("Il gatto dorme. Il cane corre. La luna brilla.")

    assert chunks == ["Il gatto dorme. Il cane corre.", "Il cane corre. La luna brilla."]


def test_long_sentence_does_not_duplicate_previous_sentence():
    strategy = FlatWindowChunkingStrategy(max_chunk_size=30, chunk_overlap=1)

    chunks = strategy.split(f"Prima frase. {LONG_SENTENCE}")

    assert chunks.count("Prima frase.") == 1


def test_sentence_after_long_one_is_not_joined_to_sentence_before_it():
    strategy = FlatWindowChunkingStrategy(max_chunk_size=30, chunk_overlap=1)

    chunks = strategy.split(f"Prima frase. {LONG_SENTENCE} Dopo.")

    assert chunks[-1] == "Dopo."


def test_long_sentence_is_split_within_max_chunk_size():
    strategy = FlatWindowChunkingStrategy(max_chunk_size=30, chunk_overlap=1)

    chunks = strategy.split(LONG_SENTENCE)

    assert all(len(chunk) <= 30 for chunk in chunks)
    assert " ".join(chunks) == LONG_SENTENCE


def test_long_word_without_spaces_is_cut_at_max_chunk_size():
    strategy = FlatWindowChunkingStrategy(max_chunk_size=10, chunk_overlap=1)

    chunks = strategy.split("a" * 25)

    assert chunks == ["a" * 10, "a" * 10, "a" * 5]


def test_overlap_is_dropped_when_it_does_not_fit_with_next_sentence():
    strategy = FlatWindowChunkingStrategy(max_chunk_size=30, chunk_overlap=1)

    chunks = strategy.split("Aaaaaaaaaaaaaaaaaaa. Bbbbbbbbbbbbbbbbbbb.")

    assert chunks == ["Aaaaaaaaaaaaaaaaaaa.", "Bbbbbbbbbbbbbbbbbbb."]


def test_overlap_keeps_newest_sentences_that_fit():
    strategy = FlatWindowChunkingStrategy(max_chunk_size=30, chunk_overlap=2)

    chunks = strategy.split("Uno uno. Due due. Tre tre tre tre.")

    assert chunks == ["Uno uno. Due due.", "Due due. Tre tre tre tre."]
