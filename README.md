# Resume / Job Matcher

Upload a resume, paste a job description, and get a match score that you can actually explain — it breaks down into three separate signals instead of spitting out one mystery number.

Live demo: https://resume-matcher-g7ezuzpx3s5zr7kcvfvrrc.streamlit.app

Repo: https://github.com/Faryaan-Khan/resume-matcher

## Demo


https://github.com/user-attachments/assets/aa35fc22-a06d-4aa8-ad37-ce56d4896f14


<img width="2846" height="1482" alt="image" src="https://github.com/user-attachments/assets/c9f20786-4a22-459b-aacf-4339a1edbcff" />

<img width="2204" height="1490" alt="image" src="https://github.com/user-attachments/assets/3f9c5523-e05a-4d7b-89ff-b04d90252e4e" />




## What it does

You give it a resume (PDF or DOCX) and a job description. It pulls the text out of the resume, scores how well it matches the job, shows you which skills you're missing, and — if you add an OpenAI key — writes suggestions for fixing the gaps and drafts a cover letter.

Scanned or image-only PDFs have no text to extract, so instead of crashing it tells you it couldn't read the file and to upload a text version.

## The score

The overall percentage is a blend of three things:

- **Skill coverage** (40%) — of the skills the job asks for, how many show up in your resume. This is matched against a curated list of skills, using word boundaries so "Java" doesn't match inside "JavaScript" and "R" doesn't match every word with an r in it.
- **Semantic similarity** (40%) — how close the two texts are in *meaning*, using embeddings and cosine similarity. This is the part that catches "built ML models" and "machine learning experience" as a match even though they share no words.
- **Keyword overlap** (20%) — shared important words, via TF-IDF. It's the weakest signal because it only sees literal words, so it gets the smallest weight and mostly acts as backup.

All three sub-scores are shown in the app, so the final number is never a black box. The weights live in `config.py` if you want to change them.

One edge case worth mentioning: if the job description has no recognizable skills, or you haven't supplied a key for the semantic signal, that signal gets dropped and the remaining weights are rescaled to still add up to 100. A missing signal won't crash the score or drag it to zero.

## Running it locally

You need Python 3.11+ and an OpenAI key.

```bash
git clone https://github.com/Faryaan-Khan/resume-matcher.git
cd resume-matcher

python -m venv venv
.\venv\Scripts\Activate.ps1        # Windows
# source venv/bin/activate         # macOS / Linux

pip install -r requirements.txt
streamlit run app.py
```

For the AI features, make a file called `.env` in the project root with:

```
OPENAI_API_KEY=sk-your-key-here
```

Locally the app reads that automatically, so you can leave the key box in the sidebar empty. The deployed version has no `.env` — there, each visitor pastes their own key (it's used for that session and never stored). Keep `.env` out of git; it's already in `.gitignore`, and an OpenAI key is real money if it leaks.

## How it's put together

```
app.py        Streamlit UI
parser.py     pulls text out of PDF/DOCX, handles unreadable files
matcher.py    the three signals, the blend, and the gap list
suggester.py  the OpenAI calls for suggestions and the cover letter
config.py     weights, model names, the local/API backend switch
styles.py     the CSS for the glass look
data/         the skills list and some sample resumes + JDs
```

The semantic signal can run two ways, switched by one line in `config.py`. The deployed app uses OpenAI embeddings, which keep the install small enough for Streamlit's free 1 GB tier. Locally you can switch it to a `sentence-transformers` model that runs on your machine — good for understanding how embeddings work, but it pulls in PyTorch and is too heavy to deploy on the free tier. Writing the function so either backend slots in was the whole point; swapping is a one-line change.

The OpenAI key handling is all in one place in `suggester.py` — one function loads the key, one function makes the call, and every failure (bad key, no internet, rate limit) gets turned into a plain message instead of a traceback.

## Stack

Python, Streamlit, pdfplumber, python-docx, scikit-learn, and the OpenAI API (`gpt-4o-mini` for the text features, `text-embedding-3-small` for semantic similarity). Deployed on Streamlit Community Cloud.

## Notes

The public app is free and runs on bring-your-own-key, so there's no cost to host and nothing to monetize yet. If I ever take it further, real usage-based charging would need accounts and a backend, which is basically a separate project.

Built by Faryaan Khan Boodhoo as a portfolio project — start to finish, from a deployed placeholder to a working app that holds up to bad inputs.
