# CredAssist

A chat helper for members of a **made-up** credit union in India. It answers credit score and bank
questions with one next step and a real quote from a guide. Urgent questions, and questions the
guides don't cover, go to a person.

This is a solo rebuild of a team hackathon project. It is not a real bank, so please don't enter
real account details.

## What works today

The member chat, the staff screen and the demo. It is online at
[credassist.onrender.com](https://credassist.onrender.com): press **Try the demo**. It runs on a free
server, so the first visit after a quiet spell can take about a minute.

For each message the engine:

1. hides anything shaped like a PAN, Aadhaar, card or account number,
2. asks the AI to sort it: question, urgent, wants a person, or something else,
3. searches the guides for the five closest sections,
4. asks the AI to answer from those sections only,
5. checks in code that every quote is made of whole sentences or lines from the section it names.

If the AI can't answer from the guides, or is down, the message goes to staff. While staff have a chat,
the AI only watches for an emergency.

## Measured results (31 December 2026)

20 questions were set aside before tuning and run once, on `gemma-4-26b-a4b-it`:

| Check | Result |
|---|---|
| Fully right | 18 of 20 |
| Urgent questions sent to staff | 3 of 3 |
| Made-up answers to questions the guides don't cover | 0 of 3 |
| Typical time per question | 2.0 seconds |

Read this with care. Twenty questions is a small set, and the same person wrote the guides and the
questions. The details are in [results](results/).

After this run, a review led to a stricter quote check and some corrected bank policies. Running the
same questions again gave 19 of 20; the one miss expects a tax limit that was removed. That second run
is only a check that nothing broke. The questions were no longer unseen, so 18 of 20 is the score.

## Run it

You need Python 3.12 and an [Adaption Labs](https://adaptionlabs.ai) API key.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
Copy-Item .env.example .env
.venv\Scripts\python scripts\ask.py
```

Before the last command, put your key in `.env`. Never commit that file.

To stop keys being committed by mistake:

```powershell
git config core.hooksPath .githooks
```

## Run the website

This also needs Node 24 and Docker.

```powershell
docker run -d --name credassist-db -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:55432:5432 postgres:17-alpine
npm --prefix web ci
npm --prefix web run build
.venv\Scripts\python -m uvicorn --factory server.app:from_environment --env-file .env
```

In `.env`, set `DATABASE_URL` to `postgresql://postgres:postgres@localhost:55432/postgres` and
`INSECURE_COOKIES` to `1`. Then open http://127.0.0.1:8000.

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

The tests use a fake AI, so they cost nothing. The server tests need the database above and are skipped
without it.

## Where things are

| Folder | What is in it |
|---|---|
| `credassist/` | the answer engine |
| `server/` | the web API, database, logins and limits |
| `web/` | the member chat and staff screen |
| `content/` | the guides and their official sources |
| `questions/` | the test questions |
| `docs/` | the design, plans and research notes |

The credit score guides are written in plain words from official pages (RBI and the credit
bureaus). The bank policies describe the made-up credit union.
