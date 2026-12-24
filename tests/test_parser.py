import io

from parser import extract_text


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
