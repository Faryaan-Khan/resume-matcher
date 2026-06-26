"""
parser.py
---------
Extracts plain text from an uploaded resume file (PDF or DOCX).

Design notes:
- One public function, extract_text(), is all the rest of the app needs.
- We return a RESULT OBJECT (a small dataclass) instead of a bare string,
  so callers can tell the difference between "here's your text" and
  "something went wrong" without guessing. This keeps Phase 4's UI simple.
- The scanned/image-only PDF case (no extractable text) is handled
  explicitly and returns a friendly message instead of crashing.
"""

from dataclasses import dataclass
import io
import re

import pdfplumber
from docx import Document


# A "dataclass" is just a lightweight container for a few named values.
# Instead of returning a plain string, extract_text() returns one of these,
# so the caller always knows whether it succeeded and why if it didn't.
@dataclass
class ParseResult:
    text: str          # the cleaned text (empty string if it failed)
    ok: bool           # True if we got usable text, False otherwise
    message: str       # a human-friendly note (error explanation, or "")

    # Convenience: lets you write `if result:` instead of `if result.ok:`
    def __bool__(self) -> bool:
        return self.ok


# Resumes with fewer than this many characters of real text are treated as
# "we couldn't read this" — almost always a scanned/image-only PDF.
MIN_USABLE_CHARS = 30


def _clean_text(raw: str) -> str:
    """Normalize messy extracted text into something tidy.

    - Convert Windows/Mac line endings to plain \\n
    - Collapse 3+ blank lines down to a single blank line
    - Strip trailing spaces on each line
    - Collapse runs of spaces/tabs into one space
    """
    if not raw:
        return ""

    text = raw.replace("\r\n", "\n").replace("\r", "\n")

    # Collapse runs of spaces and tabs (but NOT newlines) into a single space.
    text = re.sub(r"[ \t]+", " ", text)

    # Strip trailing whitespace from each line.
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)

    # Collapse 3+ consecutive newlines into exactly two (one blank line).
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def _extract_pdf(source) -> str:
    """Pull text out of a PDF using pdfplumber.

    `source` can be a file path (str) or a bytes/file-like object — pdfplumber
    accepts both, which matters because Streamlit hands us an in-memory file,
    not a path on disk.
    """
    pages_text = []
    with pdfplumber.open(source) as pdf:
        for page in pdf.pages:
            # extract_text() returns None for a page with no text layer
            # (e.g. a scanned image), so we default to "".
            pages_text.append(page.extract_text() or "")
    return "\n".join(pages_text)


def _extract_docx(source) -> str:
    """Pull text out of a DOCX using python-docx.

    We read each paragraph. (Tables/headers are possible too, but paragraphs
    cover the vast majority of resume content — we can extend later if needed.)
    """
    document = Document(source)
    paragraphs = [p.text for p in document.paragraphs]
    return "\n".join(paragraphs)


def extract_text(source, filename: str) -> ParseResult:
    """Main entry point: extract clean text from a resume file.

    Parameters
    ----------
    source : str | bytes | file-like
        The file itself — either a path on disk (for local testing) or an
        in-memory file (what Streamlit's uploader gives us).
    filename : str
        The original file name, used ONLY to detect the type by extension.

    Returns
    -------
    ParseResult
        .ok == True  -> .text holds the cleaned resume text
        .ok == False -> .message explains what went wrong (show this to user)
    """
    name = (filename or "").lower()

    # 1. Decide the file type by extension, and extract accordingly.
    try:
        if name.endswith(".pdf"):
            raw = _extract_pdf(source)
        elif name.endswith(".docx"):
            raw = _extract_docx(source)
        elif name.endswith(".doc"):
            # Old-format Word files aren't supported by python-docx.
            return ParseResult(
                text="",
                ok=False,
                message=(
                    "This looks like an old-format .doc file, which isn't "
                    "supported. Please re-save it as .docx or PDF and try again."
                ),
            )
        else:
            return ParseResult(
                text="",
                ok=False,
                message=(
                    "Unsupported file type. Please upload a PDF or DOCX resume."
                ),
            )
    except Exception as e:
        # Any library-level failure (corrupt file, etc.) lands here.
        # We never let it crash the app — we report it cleanly.
        return ParseResult(
            text="",
            ok=False,
            message=f"Couldn't read this file. It may be corrupted. ({type(e).__name__})",
        )

    # 2. Clean whatever we extracted.
    cleaned = _clean_text(raw)

    # 3. The critical edge case: empty / near-empty text.
    #    A scanned or image-only PDF reaches here with little or no text.
    if len(cleaned) < MIN_USABLE_CHARS:
        return ParseResult(
            text="",
            ok=False,
            message=(
                "We couldn't read any text from this file. If it's a scanned "
                "or photographed resume (an image), please upload a version "
                "with selectable text — a PDF exported from Word, or a DOCX."
            ),
        )

    # 4. Success.
    return ParseResult(text=cleaned, ok=True, message="")