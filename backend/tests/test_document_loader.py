import hashlib

import pymupdf
import pytest

from backend.app.services.rag.document_loader import (
    DocumentLoadError,
    DocumentLoader,
)


@pytest.fixture
def loader():
    return DocumentLoader()


@pytest.mark.parametrize(
    "extension",
    ["txt", "md", "TXT", "MD"],
)
def test_load_text_documents(
    tmp_path,
    loader,
    extension,
):
    path = tmp_path / f"knowledge.{extension}"

    content = "Revenue measures sales income."

    path.write_text(
        content,
        encoding="utf-8",
    )

    document = loader.load(path)

    assert document.filename == path.name
    assert document.document_type == extension.lower()
    assert document.page_count == 1
    assert document.pages[0].page_number == 1
    assert document.pages[0].text == content
    assert document.character_count == len(content)


def test_document_identifier(
    tmp_path,
    loader,
):
    path = tmp_path / "policy.txt"
    content = b"Business performance policy"

    path.write_bytes(content)

    document = loader.load(path)

    assert document.document_id == (
        hashlib.sha256(content).hexdigest()
    )


def test_identical_content_has_same_identifier(
    tmp_path,
    loader,
):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"

    first.write_text("Same content")
    second.write_text("Same content")

    assert (
        loader.load(first).document_id
        == loader.load(second).document_id
    )


def test_different_content_has_different_identifier(
    tmp_path,
    loader,
):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"

    first.write_text("Revenue")
    second.write_text("Profit")

    assert (
        loader.load(first).document_id
        != loader.load(second).document_id
    )


def test_missing_document(
    tmp_path,
    loader,
):
    with pytest.raises(
        DocumentLoadError,
        match="does not exist",
    ):
        loader.load(tmp_path / "missing.txt")


def test_unsupported_document(
    tmp_path,
    loader,
):
    path = tmp_path / "document.exe"
    path.write_bytes(b"invalid")

    with pytest.raises(
        DocumentLoadError,
        match="Unsupported",
    ):
        loader.load(path)


@pytest.mark.parametrize(
    "content",
    [b"", b"   ", b"\n\t\n"],
)
def test_empty_documents(
    tmp_path,
    loader,
    content,
):
    path = tmp_path / "empty.txt"
    path.write_bytes(content)

    with pytest.raises(DocumentLoadError):
        loader.load(path)


def test_oversized_document(
    tmp_path,
    loader,
    monkeypatch,
):
    monkeypatch.setattr(
        loader,
        "MAX_FILE_SIZE",
        10,
    )

    path = tmp_path / "large.txt"
    path.write_bytes(b"x" * 11)

    with pytest.raises(
        DocumentLoadError,
        match="maximum file size",
    ):
        loader.load(path)


def test_invalid_utf8(
    tmp_path,
    loader,
):
    path = tmp_path / "invalid.txt"
    path.write_bytes(b"\xff\xfe\xfa")

    with pytest.raises(
        DocumentLoadError,
        match="UTF-8",
    ):
        loader.load(path)


def test_invalid_binary_text(
    tmp_path,
    loader,
):
    path = tmp_path / "binary.txt"
    path.write_bytes(b"Revenue\x00Profit")

    with pytest.raises(
        DocumentLoadError,
        match="invalid text",
    ):
        loader.load(path)


def test_utf8_bom(
    tmp_path,
    loader,
):
    path = tmp_path / "bom.txt"
    path.write_bytes(
        b"\xef\xbb\xbfRevenue"
    )

    document = loader.load(path)

    assert document.pages[0].text == "Revenue"


def test_normalize_text(loader):
    text = "  Revenue   policy\r\n\r\n\r\nProfit\tmargin "

    assert loader.normalize_text(text) == (
        "Revenue policy\n\nProfit margin"
    )


def test_extracted_character_limit(
    tmp_path,
    loader,
    monkeypatch,
):
    monkeypatch.setattr(
        loader,
        "MAX_EXTRACTED_CHARACTERS",
        5,
    )

    path = tmp_path / "large.txt"
    path.write_text("Revenue")

    with pytest.raises(
        DocumentLoadError,
        match="allowed limit",
    ):
        loader.load(path)


def create_pdf(path, page_texts):
    with pymupdf.open() as document:
        for text in page_texts:
            page = document.new_page()

            if text:
                page.insert_text(
                    (72, 72),
                    text,
                )

        document.save(path)


def test_load_pdf(
    tmp_path,
    loader,
):
    path = tmp_path / "policy.pdf"

    create_pdf(
        path,
        [
            "Revenue policy",
            "Profit margin policy",
        ],
    )

    document = loader.load(path)

    assert document.document_type == "pdf"
    assert document.page_count == 2
    assert len(document.pages) == 2

    assert document.pages[0].page_number == 1
    assert document.pages[0].text == "Revenue policy"

    assert document.pages[1].page_number == 2
    assert document.pages[1].text == (
        "Profit margin policy"
    )


def test_pdf_preserves_original_page_numbers(
    tmp_path,
    loader,
):
    path = tmp_path / "policy.pdf"

    create_pdf(
        path,
        [
            "Revenue policy",
            "",
            "Profit policy",
        ],
    )

    document = loader.load(path)

    assert document.page_count == 3

    assert [
        page.page_number
        for page in document.pages
    ] == [1, 3]


def test_blank_pdf(
    tmp_path,
    loader,
):
    path = tmp_path / "blank.pdf"

    create_pdf(path, [""])

    with pytest.raises(
        DocumentLoadError,
        match="no extractable text",
    ):
        loader.load(path)


def test_corrupted_pdf(
    tmp_path,
    loader,
):
    path = tmp_path / "corrupted.pdf"
    path.write_bytes(b"not a valid pdf")

    with pytest.raises(DocumentLoadError):
        loader.load(path)


def test_pdf_page_limit(
    tmp_path,
    loader,
    monkeypatch,
):
    monkeypatch.setattr(
        loader,
        "MAX_PDF_PAGES",
        1,
    )

    path = tmp_path / "large.pdf"

    create_pdf(
        path,
        ["Page one", "Page two"],
    )

    with pytest.raises(
        DocumentLoadError,
        match="maximum page count",
    ):
        loader.load(path)


def test_encrypted_pdf(
    tmp_path,
    loader,
):
    path = tmp_path / "encrypted.pdf"

    with pymupdf.open() as document:
        page = document.new_page()

        page.insert_text(
            (72, 72),
            "Protected content",
        )

        document.save(
            path,
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw="test-owner-password",
            user_pw="test-user-password",
        )

    with pytest.raises(
        DocumentLoadError,
        match="Encrypted",
    ):
        loader.load(path)
