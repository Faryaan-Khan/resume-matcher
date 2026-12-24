"""
parse_worker.py
---------------
Reads one untrusted resume, in a process of its own.

parser.py starts this file, sends the upload on stdin and reads JSON back from
stdout. A hostile or broken file can make a PDF library eat all the memory or
never finish. Here that only ends this small process, not the whole app.

Usage: python parse_worker.py pdf|docx < resume
"""

import io
import json
import re
import sys
import zipfile

MAX_PAGES = 20                       # a resume is a few pages long
MAX_TEXT_CHARS = 60_000
MAX_ZIP_ENTRIES = 1_000
MAX_XML_BYTES = 10 * 1024 * 1024     # for one part of a DOCX, once unpacked
MAX_UNPACKED_BYTES = 80 * 1024 * 1024
MEMORY_LIMIT_BYTES = 1024 * 1024 * 1024
CPU_LIMIT_SECONDS = 20

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


class TooBig(Exception):
    """The file unpacks to far more than any real resume."""


def limit_resources() -> None:
    """Cap memory and CPU time. Windows has no such limits, so there only the
    timeout in parser.py applies."""
    try:
        import resource
    except ImportError:
        return
    for name, value in (("RLIMIT_AS", MEMORY_LIMIT_BYTES), ("RLIMIT_CPU", CPU_LIMIT_SECONDS),
                        ("RLIMIT_FSIZE", 20 * 1024 * 1024), ("RLIMIT_CORE", 0)):
        try:
            resource.setrlimit(getattr(resource, name), (value, value))
        except (AttributeError, ValueError, OSError):
            pass  # not supported on this system


def read_pdf(data: bytes) -> str:
    import pdfplumber

    parts, size = [], 0
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        # Pages are read one at a time, so a file with thousands costs nothing extra.
        for number, page in enumerate(pdf.pages):
            if number >= MAX_PAGES or size >= MAX_TEXT_CHARS:
                break
            # The ratio scales the word gap with the font size. The fixed default
            # joins words together in small print.
            text = page.extract_text(x_tolerance_ratio=0.15) or ""
            page.close()
            parts.append(text)
            size += len(text)
    # Fonts without a character map come out as "(cid:12)", which isn't text.
    return re.sub(r"\(cid:\d+\)", "", "\n".join(parts))


def check_zip(data: bytes) -> None:
    """Refuse zip bombs before anything is unpacked."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
    if len(entries) > MAX_ZIP_ENTRIES or sum(e.file_size for e in entries) > MAX_UNPACKED_BYTES:
        raise TooBig
    for entry in entries:
        if entry.filename.lower().endswith((".xml", ".rels")) and entry.file_size > MAX_XML_BYTES:
            raise TooBig


def paragraph_lines(root) -> list:
    """Every paragraph under `root`, in reading order.

    Unlike Document.paragraphs this includes tables, text boxes and content
    controls, which many resume templates are built from.
    """
    lines, stack = [], []

    def walk(element):
        # A loop rather than recursion, so deep nesting can't overflow the stack.
        todo = [(element, False)]
        while todo:
            node, leaving = todo.pop()
            if leaving:
                lines.append("".join(stack.pop()))
                continue
            if node.tag == FALLBACK:
                continue  # an older copy of the text box next to it
            if node.tag == W + "p":
                stack.append([])
                todo.append((node, True))
            elif stack:
                if node.tag == W + "t":
                    stack[-1].append(node.text or "")
                elif node.tag in (W + "tab", W + "br", W + "cr"):
                    stack[-1].append("\n" if node.tag != W + "tab" else "\t")
                elif node.tag == W + "noBreakHyphen":
                    stack[-1].append("-")
            todo.extend((child, False) for child in reversed(node))

    walk(root)
    return lines


def read_docx(data: bytes) -> str:
    check_zip(data)

    from docx import Document
    from docx.opc.constants import RELATIONSHIP_TYPE as RT

    document = Document(io.BytesIO(data))
    headers, footers = [], []
    for rel in document.part.rels.values():
        if rel.is_external:
            continue
        if rel.reltype == RT.HEADER:
            headers += paragraph_lines(rel.target_part.element)
        elif rel.reltype == RT.FOOTER:
            footers += paragraph_lines(rel.target_part.element)
    return "\n".join(headers + paragraph_lines(document.element.body) + footers)


def explain(exc: Exception) -> str:
    """One word for parser.py, which turns it into a message."""
    seen, chain = exc, []
    while seen is not None and len(chain) < 20:   # pdfplumber wraps the original error
        chain += [seen, *seen.args]
        seen = seen.__cause__ or seen.__context__
    if any(isinstance(e, (TooBig, MemoryError)) for e in chain):
        return "too-big"
    if any("Password" in type(e).__name__ for e in chain):
        return "password"
    return "corrupt"


def main() -> None:
    limit_resources()
    # Keep the real stdout for the answer, so a library's print can't garble it.
    out, sys.stdout = sys.stdout.buffer, sys.stderr
    try:
        data = sys.stdin.buffer.read()
        text = (read_pdf if sys.argv[1] == "pdf" else read_docx)(data)
        answer = {"text": text[:MAX_TEXT_CHARS]}
    except Exception as exc:
        answer = {"error": explain(exc)}
    out.write(json.dumps(answer).encode("ascii"))
    out.flush()


if __name__ == "__main__":
    main()
