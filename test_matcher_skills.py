"""
test_matcher_skills.py
----------------------
Manual test for SIGNAL 1 (skill coverage + gaps).
Run with:  python test_matcher_skills.py
"""

import io
import os

from parser import extract_text
from matcher import load_skills, skill_coverage

SAMPLES = os.path.join("data", "samples")


def read_resume(filename):
    """Parse a resume sample into clean text (via our Phase 1 parser)."""
    path = os.path.join(SAMPLES, filename)
    with open(path, "rb") as f:
        return extract_text(io.BytesIO(f.read()), filename=filename).text


def read_jd(filename):
    """Read a job-description .txt sample as plain text."""
    with open(os.path.join(SAMPLES, filename), "r", encoding="utf-8") as f:
        return f.read()


skills = load_skills()
print(f"Loaded {len(skills)} skills.\n")

# Two pairings that SHOULD match well, one that should NOT.
pairs = [
    ("SWE resume vs Backend JD  (expect HIGH)", "resume_software_engineer.docx", "jd_backend_engineer.txt"),
    ("DS resume vs Data Sci JD  (expect HIGH)", "resume_data_scientist.pdf", "jd_data_scientist.txt"),
    ("SWE resume vs Marketing JD (expect LOW)", "resume_software_engineer.docx", "jd_marketing_manager.txt"),
]

for label, resume_file, jd_file in pairs:
    r = skill_coverage(read_resume(resume_file), read_jd(jd_file), skills)
    print("=" * 70)
    print(label)
    print("=" * 70)
    print(f"  Coverage : {r['score']*100:.0f}%  ({len(r['matched_skills'])}/{r['jd_skill_count']})")
    print(f"  Job wants: {', '.join(r['jd_skills'])}")
    print(f"  Matched  : {', '.join(r['matched_skills'])}")
    print(f"  Missing  : {', '.join(r['missing_skills']) or '(none)'}\n")

    # --- Signal 2 quick check ---
from matcher import keyword_overlap

print("KEYWORD OVERLAP (TF-IDF):")
for label, resume_file, jd_file in pairs:
    score = keyword_overlap(read_resume(resume_file), read_jd(jd_file))["score"]
    print(f"  {label:42s} -> {score*100:.0f}%")

# --- Signal 3 quick check (semantic similarity, Path B) ---
from matcher import semantic_similarity

print("\nSEMANTIC SIMILARITY (Path B — first run downloads ~80MB model):")
for label, resume_file, jd_file in pairs:
    score = semantic_similarity(read_resume(resume_file), read_jd(jd_file))["score"]
    print(f"  {label:42s} -> {score*100:.0f}%")

# --- Full blend gut-check (all three signals + overall) ---
from matcher import match_resume_to_jd

print("\n" + "#" * 60)
print("FULL MATCH (blended overall + sub-scores)")
print("#" * 60)
for label, resume_file, jd_file in pairs:
    r = match_resume_to_jd(read_resume(resume_file), read_jd(jd_file), skills)
    print(f"\n{label}")
    print(f"  OVERALL : {r['overall']*100:.0f}%")
    print(f"    skills   {r['skill_score']*100:5.0f}%  x0.40")
    print(f"    semantic {r['semantic_score']*100:5.0f}%  x0.40")
    print(f"    keyword  {r['keyword_score']*100:5.0f}%  x0.20")
    print(f"    gaps: {', '.join(r['missing_skills']) or '(none)'}")