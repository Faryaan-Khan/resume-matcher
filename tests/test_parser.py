import io
import time
import zipfile
import zlib

import pytest
from docx import Document
from docx.oxml import parse_xml

import parser
from parser import MESSAGES, extract_text


def make_docx(edit) -> bytes:
    document, out = Document(), io.BytesIO()
    edit(document)
    document.save(out)
    return out.getvalue()


def with_document_xml(xml: bytes) -> bytes:
    """A DOCX whose main part is replaced by `xml`."""
    out = io.BytesIO()
    with (zipfile.ZipFile(io.BytesIO(make_docx(lambda d: None))) as old,
          zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new):
        for name in old.namelist():
            new.writestr(name, xml if name == "word/document.xml" else old.read(name))
    return out.getvalue()


def make_pdf(content: bytes, pages: int = 1) -> bytes:
    """A small PDF whose pages all draw the same `content`."""
    packed = zlib.compress(content, 9)
    kids = b" ".join(b"%d 0 R" % (5 + n) for n in range(pages))
    page = (b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 3 0 R"
            b"/Resources<</Font<</F1 4 0 R>>>>>>")
    objects = [b"<</Type/Catalog/Pages 2 0 R>>",
               b"<</Type/Pages/Count %d/Kids[%s]>>" % (pages, kids),
               b"<</Length %d/Filter/FlateDecode>>stream\n" % len(packed) + packed + b"\nendstream",
               b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"] + [page] * pages
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    size = len(objects) + 1
    table = b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return (out + b"xref\n0 %d\n0000000000 65535 f \n" % size + table
            + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (size, len(out)))


LINE = b"BT /F1 9 Tf 20 700 Td (Python developer with Docker and SQL experience) Tj ET\n"


def test_reads_docx(resume):
    result = resume("resume_software_engineer.docx")
    assert result.ok
    assert "Jordan Mercer" in result.text


def test_reads_pdf(resume):
    result = resume("resume_data_scientist.pdf")
    assert result.ok
    assert "Priya Nair" in result.text


def test_scanned_pdf_gets_a_friendly_message(resume):
    result = resume("resume_scanned_image_only.pdf")
    assert not result.ok
    assert result.text == ""
    assert "selectable text" in result.message


def test_corrupt_file_does_not_crash():
    result = extract_text(io.BytesIO(b"not a pdf"), "resume.pdf")
    assert not result.ok
    assert "corrupted" in result.message


def test_unsupported_types_are_explained():
    assert ".docx" in extract_text(io.BytesIO(b""), "resume.doc").message
    assert "Unsupported" in extract_text(io.BytesIO(b""), "resume.txt").message


def test_reads_tables_headers_text_boxes_and_content_controls():
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

    def edit(document):
        document.add_paragraph("Alex Tan, developer")
        table = document.add_table(1, 2)
        table.cell(0, 0).text = "Python"
        table.cell(0, 1).text = "Docker"
        document.sections[0].header.paragraphs[0].text = "alex@example.com"
        control = (f"<w:sdt {w}><w:sdtContent><w:p><w:r><w:t>Kubernetes</w:t></w:r></w:p>"
                   "</w:sdtContent></w:sdt>")
        document.element.body.insert(0, parse_xml(control))

    text = extract_text(make_docx(edit), "a.docx").text
    for word in ("alex@example.com", "Kubernetes", "Alex Tan, developer", "Python", "Docker"):
        assert word in text.split("\n")


def test_the_same_upload_can_be_read_twice():
    file = io.BytesIO(make_pdf(LINE))
    assert extract_text(file, "a.pdf").ok
    assert extract_text(file, "a.pdf").ok


def test_joined_letters_and_hidden_characters_are_cleaned():
    assert parser._clean_text("con\ufb01g\u200b\x00 ok\ud800") == "config ok"


def test_content_must_match_the_extension():
    assert extract_text(b"MZ\x90 a program", "resume.pdf").message == MESSAGES["corrupt"]
    assert extract_text(make_pdf(LINE), "resume.docx").message == MESSAGES["corrupt"]
    assert extract_text(b"\xd0\xcf\x11\xe0 locked", "resume.docx").message == MESSAGES["password"]


def test_file_size_limit(monkeypatch):
    monkeypatch.setattr(parser, "MAX_FILE_MB", 0)
    assert extract_text(io.BytesIO(b"%PDF-1.4"), "a.pdf").message == MESSAGES["too-large"]


# --- Hostile files: each must end quickly with a message ---

def test_docx_zip_bomb_is_refused():
    bomb = with_document_xml(b"<a>" + b"A" * 60_000_000 + b"</a>")
    assert len(bomb) < 200_000
    assert extract_text(bomb, "a.docx").message == MESSAGES["too-big"]


def test_docx_cannot_read_server_files_or_expand_entities(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET " * 10)
    body = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>%s</w:t></w:r></w:p></w:body></w:document>")
    filler = "a perfectly normal resume line about Python &x;"
    external = f'<!DOCTYPE d [<!ENTITY x SYSTEM "{secret.as_uri()}">]>' + body % filler
    assert "TOP-SECRET" not in extract_text(with_document_xml(external.encode()), "a.docx").text

    nested = "".join(f'<!ENTITY {b} "{f"&{a};" * 20}">' for a, b in zip("abcdefg", "bcdefgh"))
    laughs = f'<!DOCTYPE d [<!ENTITY a "{"A" * 1000}">{nested}]>' + body % "&h;"
    assert not extract_text(with_document_xml(laughs.encode()), "a.docx").ok


def test_pdf_with_thousands_of_pages_is_cut_short():
    start = time.monotonic()
    assert extract_text(make_pdf(LINE, pages=3000), "a.pdf").ok
    assert time.monotonic() - start < 15


def test_a_file_that_never_finishes_is_stopped(monkeypatch):
    monkeypatch.setattr(parser, "READ_TIMEOUT_SECONDS", 1)
    assert extract_text(make_pdf(LINE * 50_000), "a.pdf").message == MESSAGES["timeout"]


def test_pdf_memory_bomb_ends_only_the_reader():
    pytest.importorskip("resource", reason="Windows has no memory limit for a process")
    assert not extract_text(make_pdf(b" " * 600_000_000), "a.pdf").ok


def test_the_reader_never_sees_the_api_key(monkeypatch):
    seen = {}

    def fake(*args, **kwargs):
        seen.update(kwargs["env"])
        raise OSError
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    monkeypatch.setattr(parser.subprocess, "run", fake)
    extract_text(make_pdf(LINE), "a.pdf")
    assert "PYTHONPATH" in seen
    assert "sk-secret" not in "".join(seen.values())
