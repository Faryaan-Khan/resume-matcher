"""
test_suggester.py
-----------------
Manual check for the Phase 3 LLM features. It:
  1. parses a sample resume   (Phase 1 parser),
  2. reads a sample JD,
  3. computes the gap list    (Phase 2 matcher),
  4. asks the LLM for suggestions + a cover letter (Phase 3 suggester).

Needs an OpenAI key in your .env (OPENAI_API_KEY=sk-...). If NO key is found,
it prints the friendly message instead of crashing -- which is exactly the
behaviour we want.

Run with:  python test_suggester.py
"""

import io
import os

from parser import extract_text
from matcher import match_resume_to_jd, load_skills
from suggester import generate_suggestions, generate_cover_letter, has_api_key

SAMPLES = os.path.join("data", "samples")
RESUME_FILE = "resume_software_engineer.docx"
JD_FILE = "jd_backend_engineer.txt"


def read_resume(filename):
    path = os.path.join(SAMPLES, filename)
    with open(path, "rb") as f:
        return extract_text(io.BytesIO(f.read()), filename=filename).text


def read_jd(filename):
    with open(os.path.join(SAMPLES, filename), "r", encoding="utf-8") as f:
        return f.read()


resume_text = read_resume(RESUME_FILE)
jd_text = read_jd(JD_FILE)

# Reuse the matcher to get the REAL gap list, so suggestions are grounded.
match = match_resume_to_jd(resume_text, jd_text, load_skills())
missing = match["missing_skills"]

print("=" * 70)
print(f"Resume: {RESUME_FILE}   JD: {JD_FILE}")
print(f"Overall match : {match['overall'] * 100:.0f}%")
print(f"Missing skills: {', '.join(missing) or '(none)'}")
print(f"API key found : {has_api_key()}")
print("=" * 70)

print("\n--- SUGGESTIONS ---")
sug = generate_suggestions(resume_text, jd_text, missing)
if sug.ok:
    for i, bullet in enumerate(sug.suggestions, 1):
        print(f"  {i}. {bullet}")
else:
    print(f"  (friendly error, no crash) {sug.message}")

print("\n--- COVER LETTER ---")
cl = generate_cover_letter(resume_text, jd_text, applicant_name="Jordan Mercer")
if cl.ok:
    print(cl.cover_letter)
else:
    print(f"  (friendly error, no crash) {cl.message}")