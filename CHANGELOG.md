# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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

[1.0.0]: https://github.com/Faryaan-Khan/resume-matcher/releases/tag/v1.0.0
