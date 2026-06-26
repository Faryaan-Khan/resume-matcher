"""
test_parser.py
--------------
Quick manual test: run parser.extract_text() against every sample file
and print a one-line verdict for each. Run with:  python test_parser.py
"""

import os
from parser import extract_text

SAMPLES_DIR = os.path.join("data", "samples")

# Only resume files go through the parser. The .txt JDs are pasted text in the
# real app, so we don't parse them here — but we'll list them so you see them.
RESUME_FILES = [
    "resume_software_engineer.docx",
    "resume_data_scientist.pdf",
    "resume_scanned_image_only.pdf",
]

print("=" * 70)
print("PARSER TEST — running extract_text() on each sample resume")
print("=" * 70)

for fname in RESUME_FILES:
    path = os.path.join(SAMPLES_DIR, fname)

    if not os.path.exists(path):
        print(f"\n[MISSING] {fname} — not found in {SAMPLES_DIR}")
        continue

    # Open the file as raw bytes and wrap it so it behaves like Streamlit's
    # in-memory upload (this proves the parser works the same way it will live).
    with open(path, "rb") as f:
        import io
        file_like = io.BytesIO(f.read())

    result = extract_text(file_like, filename=fname)

    print(f"\n--- {fname} ---")
    if result.ok:
        preview = result.text[:120].replace("\n", " ")
        print(f"  STATUS : OK ({len(result.text)} chars)")
        print(f"  PREVIEW: {preview}...")
    else:
        print(f"  STATUS : FRIENDLY ERROR (handled, did not crash)")
        print(f"  MESSAGE: {result.message}")

print("\n" + "=" * 70)
print("Done. Expected: 2 OK (docx + ds pdf), 1 FRIENDLY ERROR (scanned pdf).")
print("=" * 70)