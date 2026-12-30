# Mizan AI

Mizan helps web teams find facts across English and Arabic pages, inspect possible inconsistencies and export evidence for editors.

## Start here

The landing page is [docs/index.html](docs/index.html). GitHub Pages serves the contents of `docs/`. The interactive tools run in Streamlit with [mvp/app.py](mvp/app.py) as the entry point.

| Tool | Streamlit route | Purpose |
|---|---|---|
| Website audit | `?view=audit` | Read up to five public HTML pages from a starting URL. Search and filter inventory entries and export findings. |
| Sample audit | `?view=sample` | Try the same workflow with a fictional museum and no external requests. |
| Deadline tools | `?view=deadlines` | Review admissions against a calendar, explore saved school examples or compare a pasted date. |

## Local development

Use Python 3.12 and an isolated environment. From the repository root run the following commands.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m streamlit run mvp/app.py --server.address 127.0.0.1 --server.port 8511
```

Open [the local homepage](http://127.0.0.1:8511/). The same Streamlit server runs all three tools. Select **Back to home** or the Mizan AI logo to return to the homepage. The standalone GitHub Pages site links to [the hosted app](https://mizan-ai-demo.streamlit.app/).

## Scope

The live audit reads HTML over HTTPS on a public domain and its www alias. It checks crawl instructions and excludes query strings, off-site redirects and downloads. It does not sign in or execute website JavaScript. Coverage may be incomplete. Each page is limited to 2 MB and about 600 readable blocks.

Rules index fees, hours, contacts, locations, dates, requirements, services and repeated content. Labels, dates and identical passages can identify possible conflicts, past deadlines and duplicated wording. Check the source and intended audience before changing anything. The full inventory CSV includes reviewed entries. The open findings CSV excludes them. Review state belongs to the current session.

Rules work without credentials. If a server-side OpenAI key is configured, a visitor can opt into an additional comparison of up to 24 short passages in a single request. The separate educational example can send fictional excerpts to OpenAI. Never enter private information or put credentials in the static site.
