# Security Policy

## How your data is handled

- **Your resume** is read in memory for the current session. The app does not save it.
- **Your OpenAI key** is used for the current session only. The app does not save or log it.
- **With a key**, analysing a match sends the text of your resume and the job description to OpenAI to
  compare their meaning. Suggestions and cover letters send that text too.
- **Without a key**, the app makes no OpenAI calls.
- The live app runs on Streamlit Community Cloud, so what you enter passes through Streamlit's servers.

If you run your own copy, keep your key in `.env` or `.streamlit/secrets.toml`. Git ignores both. If a key
ever leaks, revoke it in your OpenAI account straight away. If you put a key in the secrets of a public
deployment, every visitor spends it.

## Supported versions

Only the latest release and the `master` branch receive fixes.

## Reporting a vulnerability

Please don't put the details in a public issue. If the repository's **Security** tab shows **Report a
vulnerability**, use that. Otherwise, open an issue that only asks for a private channel, and the
maintainer will follow up.
