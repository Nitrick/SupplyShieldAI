from app.services.rag.text_chunker import TextChunker


def test_short_text_creates_one_chunk():
    chunker = TextChunker(chunk_size=1000)

    result = chunker.chunk_document(
        "Supplier lead time is 10 days."
    )

    assert len(result) == 1
    assert result[0]["chunk_index"] == 0
    assert result[0]["page_number"] is None


def test_long_text_is_split_into_chunks():
    chunker = TextChunker(
        chunk_size=100,
        overlap=20,
    )

    text = " ".join(
        [f"Supply chain sentence number {i}." for i in range(30)]
    )

    result = chunker.chunk_document(text)

    assert len(result) > 1
    assert all(
        len(chunk["content"]) <= 100
        for chunk in result
    )


def test_pdf_page_references_are_preserved():
    chunker = TextChunker(chunk_size=1000)

    text = (
        "[PAGE 1]\n"
        "Supplier lead time is 10 days.\n\n"
        "[PAGE 2]\n"
        "Expedited lead time is 5 days."
    )

    result = chunker.chunk_document(text)

    assert len(result) == 2
    assert result[0]["page_number"] == 1
    assert result[1]["page_number"] == 2


def test_chunk_indexes_are_sequential():
    chunker = TextChunker(
        chunk_size=100,
        overlap=20,
    )

    text = " ".join(
        [f"Material requirement {i}." for i in range(30)]
    )

    result = chunker.chunk_document(text)

    assert [
        chunk["chunk_index"] for chunk in result
    ] == list(range(len(result)))


def test_invalid_overlap_is_rejected():
    try:
        TextChunker(
            chunk_size=100,
            overlap=100,
        )
        assert False, "Expected invalid overlap error."

    except ValueError as exc:
        assert "Overlap" in str(exc)