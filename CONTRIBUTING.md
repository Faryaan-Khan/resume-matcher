# Contributing to Resume / Job Matcher

Bug reports, new skills and improvements are all welcome. By taking part you agree to follow the
[Code of Conduct](CODE_OF_CONDUCT.md).

## Setup

You need Python 3.11 or later.

```bash
git clone https://github.com/Faryaan-Khan/resume-matcher.git
cd resume-matcher
python -m venv venv
source venv/bin/activate           # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
streamlit run app.py
```

## Before you open a pull request

```bash
ruff check .
pytest
```

The tests never call OpenAI and don't need a key.

## Where things go

- **A skill the app misses:** add it to [`data/skills.txt`](data/skills.txt), one per line, under the
  heading that fits. Put other names for the same skill after it, split by `|`. If the skill is also an
  everyday word, add it to `AMBIGUOUS` in [`matcher.py`](matcher.py) as well.
- **Reading files:** only in [`parse_worker.py`](parse_worker.py), never in the app's own process.
- **AI text:** show it as plain text, never through `st.markdown`.
- **Weights and model names:** only in [`config.py`](config.py).
- **OpenAI text calls:** only through `_call_llm` in [`suggester.py`](suggester.py), so that every
  failure becomes a plain message.
- **Page and styling:** [`app.py`](app.py) and [`styles.py`](styles.py). Add before and after screenshots.

Never commit an API key or a real person's resume. The samples in `data/samples` are made up.
