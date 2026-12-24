"""
parser.py
---------
Extracts plain text from an uploaded resume file (PDF or DOCX).

Design notes:
- One public function, extract_text(), is all the rest of the app needs.
- We return a RESULT OBJECT (a small dataclass) instead of a bare string,
  so callers can tell the difference between "here's your text" and
  "something went wrong" without guessing.
- An upload is untrusted. The PDF and DOCX libraries never run in the app
  itself: parse_worker.py reads the file in a separate process with a time
  and memory limit, so a hostile file can't freeze or crash the app.
"""

import json
import os
import re
import subprocess
import sys
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path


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

# Keep in step with maxUploadSize in .streamlit/config.toml.
MAX_FILE_MB = 10

READ_TIMEOUT_SECONDS = 25
QUEUE_TIMEOUT_SECONDS = 30

# At most this many files are read at once, across all visitors. The rest wait
# their turn, so a burst of heavy files can't use up the server's memory.
_slots = threading.BoundedSemaphore(2)

WORKER = Path(__file__).resolve().with_name("parse_worker.py")

# The worker gets only what Python needs to start, and never an API key.
_WORKER_ENV = ("PATH", "HOME", "LANG", "LD_LIBRARY_PATH", "SYSTEMROOT", "TEMP", "TMP")

MESSAGES = {
    "too-large": f"This file is over {MAX_FILE_MB} MB. Please upload a smaller PDF or DOCX.",
    "too-big": "This file is too complex to read. Please export your resume again as a simple PDF or DOCX.",
    "timeout": "This file took too long to read. Please export your resume again as a simple PDF or DOCX.",
    "busy": "The app is busy reading other files. Please try again in a moment.",
    "password": "This file is password protected. Please remove the password and upload it again.",
    "corrupt": "Couldn't read this file. It may be corrupted, or not really a PDF or DOCX.",
    "old-doc": ("This looks like an old-format .doc file, which isn't supported. "
                "Please re-save it as .docx or PDF and try again."),
    "unsupported": "Unsupported file type. Please upload a PDF or DOCX resume.",
    "no-text": ("We couldn't read any text from this file. If it's a scanned "
                "or photographed resume (an image), please upload a version "
                "with selectable text — a PDF exported from Word, or a DOCX."),
}


def _clean_text(raw: str) -> str:
    """Normalize messy extracted text into something tidy.

    - Turn joined letters such as "ﬁ" back into "fi", and drop invisible characters
    - Convert Windows/Mac line endings to plain \\n
    - Collapse 3+ blank lines down to a single blank line
    - Strip trailing spaces on each line
    - Collapse runs of spaces/tabs into one space
    """
    if not raw:
        return ""

    text = unicodedata.normalize("NFKC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Control, invisible and unpaired characters break matching and requests.
    text = "".join(c for c in text
                   if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Cs"))

    # Collapse runs of spaces and tabs (but NOT newlines) into a single space.
    text = re.sub(r"[ \t]+", " ", text)

    # Strip trailing whitespace from each line.
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)

    # Collapse 3+ consecutive newlines into exactly two (one blank line).
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def _run_worker(kind: str, data: bytes) -> dict:
    """Read the file in a separate process. Returns {"text"} or {"error"}."""
    env = {name: os.environ[name] for name in _WORKER_ENV if name in os.environ}
    # The same libraries as the app, wherever the host installed them.
    env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)

    if not _slots.acquire(timeout=QUEUE_TIMEOUT_SECONDS):
        return {"error": "busy"}
    try:
        done = subprocess.run([sys.executable, str(WORKER), kind], input=data, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=READ_TIMEOUT_SECONDS)
        if done.returncode != 0:
            return {"error": "too-big"}   # stopped by its CPU or memory limit
        return json.loads(done.stdout)
    except subprocess.TimeoutExpired:
        return {"error": "timeout"}
    except (OSError, ValueError):
        return {"error": "corrupt"}
    finally:
        _slots.release()


def _fail(reason: str) -> ParseResult:
    return ParseResult(text="", ok=False, message=MESSAGES.get(reason, MESSAGES["corrupt"]))


def extract_text(source, filename: str) -> ParseResult:
    """Main entry point: extract clean text from a resume file.

    Parameters
    ----------
    source : bytes | file-like
        The file itself — its bytes, or an open binary file such as what
        Streamlit's uploader gives us.
    filename : str
        The original file name, used ONLY to detect the type by extension.

    Returns
    -------
    ParseResult
        .ok == True  -> .text holds the cleaned resume text
        .ok == False -> .message explains what went wrong (show this to user)
    """
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        kind = "pdf"
    elif name.endswith(".docx"):
        kind = "docx"
    else:
        return _fail("old-doc" if name.endswith(".doc") else "unsupported")

    limit = MAX_FILE_MB * 1024 * 1024
    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
    else:
        # Rewind first: the page may have read this same upload before.
        source.seek(0)
        data = source.read(limit + 1)
    if len(data) > limit:
        return _fail("too-large")

    # The content has to match the extension. A password-protected DOCX is
    # stored in the old Office container, so it's worth telling apart.
    if kind == "docx" and data.startswith(b"\xd0\xcf\x11\xe0"):
        return _fail("password")
    if not (b"%PDF-" in data[:1024] if kind == "pdf" else data.startswith(b"PK")):
        return _fail("corrupt")

    answer = _run_worker(kind, data)
    if "error" in answer:
        return _fail(answer["error"])

    # A scanned or image-only PDF reaches here with little or no text.
    cleaned = _clean_text(answer["text"])
    if len(cleaned) < MIN_USABLE_CHARS:
        return _fail("no-text")
    return ParseResult(text=cleaned, ok=True, message="")
