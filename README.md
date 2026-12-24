<div align="center">

# Resume / Job Matcher

**Upload a resume, paste a job description, and get a match score you can actually explain.**

**[Open the live app →](https://resume-matcher-g7ezuzpx3s5zr7kcvfvrrc.streamlit.app)**

[![Tests](https://github.com/Faryaan-Khan/resume-matcher/actions/workflows/ci.yml/badge.svg)](https://github.com/Faryaan-Khan/resume-matcher/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Faryaan-Khan/resume-matcher?sort=semver)](https://github.com/Faryaan-Khan/resume-matcher/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
<br>
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![OpenAI API](https://img.shields.io/badge/OpenAI-API-412991)

<img alt="A sample resume scored against a backend job: 74% overall, 12 matched skills and one gap" src="docs/screenshots/results.jpg" width="900">

</div>

> [!NOTE]
> The live app sleeps when nobody has used it for a while. If you see "This app has gone to sleep", press the button and give it a moment.

---

## Why

Most resume checkers give you one number and no reason for it. This one splits the score into three signals, shows all of them, and lists exactly which of the job's skills your resume doesn't mention.

## Features

| | |
| --- | --- |
| **Explainable score** | One percentage, with the three signals and the weights behind it. |
| **Skills gap list** | Which skills the job asks for, which your resume covers and which are missing. |
| **AI suggestions** | Specific improvements based on the gap list. Needs an OpenAI key. |
| **Cover letter** | A draft written from your resume, which you can edit and download. Needs an OpenAI key. |
| **Bring your own key** | Paste a key for the session. The app never stores it, and scoring works without one. |
| **Handles bad files** | Scanned, corrupt, locked and hostile files get a clear message instead of a crash. |

## AI features

The suggestions, the cover letter and the semantic score need a key, and it has to be an **OpenAI** key. Keys from other providers, such as Anthropic or Google, don't work. The app checks the key as soon as you enter it, and tells you if it's wrong. The check is free, and you pay OpenAI only for what you use.

| Used for | Model |
| --- | --- |
| Suggestions and cover letter | [`gpt-6-luna`](https://developers.openai.com/api/docs/models/gpt-6-luna) |
| Semantic score | `text-embedding-3-small` |

These are fixed for everyone who uses the app. If you run your own copy, you can change them in [`config.py`](config.py). Everything else works without a key.

## Demo

https://github.com/user-attachments/assets/aa35fc22-a06d-4aa8-ad37-ce56d4896f14

## Screenshots

| Start page | The three signals |
| --- | --- |
| ![Start page with the resume upload and job description box](docs/screenshots/home.jpg) | ![Raw analysis tab with each signal and the weights used](docs/screenshots/signals.jpg) |
| **AI suggestions** | **Cover letter** |
| <img alt="AI suggestions for closing the skills gap" src="https://github.com/user-attachments/assets/c9f20786-4a22-459b-aacf-4339a1edbcff"> | <img alt="Generated cover letter, ready to edit and download" src="https://github.com/user-attachments/assets/3f9c5523-e05a-4d7b-89ff-b04d90252e4e"> |
| **A weak match** | **A scanned resume** |
| ![A software resume scored against a marketing job](docs/screenshots/weak-match.jpg) | ![Clear message for a PDF with no readable text](docs/screenshots/scanned.jpg) |
| **A wrong key** | **On a phone** |
| ![A red error under the key box, with the AI features still off](docs/screenshots/wrong-key.jpg) | <img alt="The score on a phone" src="docs/screenshots/phone.jpg" width="260"> |

Every resume shown is a made-up sample from [`data/samples`](data/samples).

## How the score works

| Signal | Weight | What it measures |
| --- | ---: | --- |
| **Skill coverage** | 40% | How many of the skills the job asks for appear in your resume. It checks a [curated list](data/skills.txt) and matches whole words, so "Java" doesn't match inside "JavaScript". Other names count too, such as "Postgres" for PostgreSQL. |
| **Semantic similarity** | 40% | How close the two texts are in meaning, using embeddings. It can link "built ML models" with "machine learning experience". |
| **Keyword overlap** | 20% | Important words both texts share, using TF-IDF. It only sees literal words, so it counts least. |

If a signal can't be used, it is left out and the other weights are scaled up to 100%. Without an OpenAI key, for example, the score is 67% skills and 33% keywords. The app shows the weights it really used.

**Worked example:** the sample software engineer resume against the sample backend job, without a key.

| Signal | Score | Weight used | Adds |
| --- | ---: | ---: | ---: |
| Skill coverage (12 of 13 skills) | 92.3% | 66.7% | 61.5 |
| Keyword overlap | 37.9% | 33.3% | 12.6 |
| **Overall** | | | **74%** |

The score compares wording. It doesn't judge how good a candidate is, and it isn't how any employer's own system scores you.

## How it works

```mermaid
flowchart LR
    A["Resume<br/>PDF or DOCX"] --> B["parser.py<br/>clean text"]
    J["Job description"] --> C["matcher.py<br/>three signals"]
    B --> C
    C --> D["Score, matched skills<br/>and gaps"]
    D --> E["suggester.py<br/>suggestions and cover letter"]
    K["Your OpenAI key<br/>(optional)"] -.-> C
    K -.-> E
```

The semantic signal has two interchangeable backends, chosen by one line in [`config.py`](config.py):

- **OpenAI embeddings** (the default), which keep the install small enough for free hosting.
- **A local `sentence-transformers` model**, which needs no key for scoring but pulls in PyTorch. Install it with `pip install sentence-transformers`.

## Getting started

You need Python 3.11 or later.

```bash
git clone https://github.com/Faryaan-Khan/resume-matcher.git
cd resume-matcher

python -m venv venv
.\venv\Scripts\Activate.ps1        # Windows
# source venv/bin/activate         # macOS / Linux

pip install -r requirements.txt
streamlit run app.py
```

To avoid pasting a key each time, copy `.env.example` to `.env` and put your OpenAI key in it. Git ignores `.env`.

### Tests

```bash
pip install -r requirements-dev.txt
ruff check .
pytest
```

The tests use the sample files, never call OpenAI and need no key.

## Project structure

```
resume-matcher/
├── app.py              # the Streamlit page
├── parser.py           # checks an upload and returns its text
├── parse_worker.py     # reads the file in a separate, limited process
├── matcher.py          # the three signals, the blend and the gap list
├── suggester.py        # suggestions and cover letter through OpenAI
├── config.py           # weights, model names and the semantic backend
├── styles.py           # the glass look
├── data/
│   ├── skills.txt      # the skills it recognises
│   └── samples/        # made-up resumes and job descriptions
├── docs/screenshots/
└── tests/
```

## Privacy

The app's own page loads nothing from other sites, but Streamlit's hosting adds its own analytics around the live app. Your resume is read in memory and the app doesn't store it. With a key, the text of your resume and the job description goes to OpenAI for the semantic score, suggestions and cover letter. Without a key, nothing goes to OpenAI. More in [SECURITY.md](SECURITY.md).

## Contributing

Bug reports and missing skills are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Changes are listed in the [changelog](CHANGELOG.md).

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Faryaan Khan.
