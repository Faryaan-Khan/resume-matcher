# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.0] - 2026-12-25

### Added

- 26 more skills, including .NET, Laravel, Tailwind, Flutter, Kafka, Firebase, PowerPoint and SAP.
- A hint to analyze again when a key is added after the score, so the semantic signal is included.

### Changed

- Tidier on phones: the title stays on one line, and the page no longer shows through the buttons at the top.
- Plainer wording in the settings, and no letter counter on top of the key.

### Fixed

- The AI saw only the first 6,000 characters of a resume or job post, so longer ones lost their ending. It
  now reads 20,000.
- Skills written next to Chinese, Japanese or Korean text were missed, and a Chinese job post without spaces
  was refused as too short.
- Analyzing the same resume and job again deleted the AI suggestions and an edited cover letter.
- A score shown as 70% could be labelled "Moderate match".
- AI suggestions starting with a number such as "3.5 years" lost the "3.", and an opening line such as "Here are
  some ideas" was listed as a suggestion.
- "Sem 1", "slack off" and "spring into action" counted as skills.
- Screen readers read out the names of the icons.

## [1.2.0] - 2026-12-25

### Fixed

- A pasted key is now checked with OpenAI straight away, for free. A wrong key shows a red error and keeps
  the AI buttons off. Before, anything typed in the box counted as a key.

## [1.1.0] - 2026-12-25

### Security

- Uploads are read in a separate process with a time and memory limit, so a hostile PDF or DOCX can't
  freeze or crash the app. Zip bombs, endless PDFs and files that aren't what they claim are refused.
- AI answers are shown as plain text. Hidden instructions in a job post could otherwise have made the page
  load an outside image or show a disguised link.
- The resume and job description are marked as untrusted data in every AI request.
- Libraries updated, which closes the known security holes in Pillow. A weekly check looks for new ones.
- Uploads are limited to 10 MB and job descriptions to 20,000 characters.
- Visitors no longer see code or file paths if something goes wrong.
- The app's own page loads nothing from other sites. The icon font used to come from Google.

### Changed

- AI features use `gpt-6-luna`, because OpenAI shuts `gpt-4o-mini` down on 14 January 2027.
- OpenAI requests give up after 45 seconds instead of 10 minutes.
- Other names for a skill now count, such as Postgres, K8s, NodeJS and "problem-solving".

### Added

- The README says which AI models are used, and that only OpenAI keys work.

### Fixed

- DOCX text in tables, text boxes, headers and content controls was ignored.
- Words in small PDF print could run together, which hid skills.
- Everyday words counted as skills, such as "excel at", "go to", "R&D" and "Spring 2027".
- Text made only of very common words crashed the page.
- The downloaded cover letter left out edits.
- An old score stayed on the page under an error, or after the resume or job description changed.
- A rejected OpenAI key is now explained instead of "semantic unavailable".

## [1.0.0] - 2026-12-24

First tagged release. The app itself was built and deployed in June 2026.

### Added

- Resume reader for PDF and DOCX, with a clear message for scanned, corrupt or unsupported files.
- Match score blended from skill coverage, semantic similarity and keyword overlap, with each signal shown.
- Matched and missing skills, from a list of 138 skills.
- Resume suggestions and an editable, downloadable cover letter, using the visitor's own OpenAI key.
- Semantic similarity through OpenAI embeddings, or a local `sentence-transformers` model.
- Automated tests on every push and pull request, replacing the manual test scripts.
- MIT licence, contributing guide, security policy, code of conduct and issue forms.

### Fixed

- A skipped signal now shows "n/a" instead of 0%, and the blend shows the weights really used. Without a
  key, the page used to say 40% skills + 40% semantic + 20% keyword when it had used 67% skills + 33% keyword.
- The privacy note now says that adding a key also sends text to OpenAI for the semantic score.
- The result tabs no longer run into each other.

[1.3.0]: https://github.com/Faryaan-Khan/resume-matcher/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/Faryaan-Khan/resume-matcher/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/Faryaan-Khan/resume-matcher/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/Faryaan-Khan/resume-matcher/releases/tag/v1.0.0
