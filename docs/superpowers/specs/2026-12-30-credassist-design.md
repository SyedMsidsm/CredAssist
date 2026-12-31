# CredAssist: design

Date: 30 December 2026
Status: approved by Syed on 30 December 2026. No app code exists yet.
Repo: https://github.com/SyedMsidsm/CredAssist (public, empty)

Items marked **(my call)** were chosen by Claude, not by Syed. Change any of them.

## 1. In short

CredAssist is a chat helper for members of a demo credit union in India.

- A member asks about their **credit score** or about the credit union's **services**.
- If the guides cover it, they get a short answer, one next step, and the exact sentence it came from.
- If the guides don't cover it, or it is urgent, the AI does not guess. A staff member sees it live and replies in the same chat.

## 2. Why

**Syed's goal:** "people finally understand their credit score and know how to improve it."

**Who it is for:** people in India who were never taught how credit works.

**Second goal:** an honest resume project for internship applications (Shiktra first), with a live link and something real to explain in an interview.

**Why rebuild:** the older hackathon version (a team project) no longer works properly. Its AI model was switched off, and the app hid this by falling back to keyword rules. It also sent the wrong questions to staff, had no login, and put every visitor in one shared chat.

## 3. Goals and limits

**Version 1 must**

1. Answer credit score questions in plain words, with one next step and a real quote.
2. Answer bank questions from the six credit union policies, in the same way.
3. Pass urgent or uncovered questions to staff, live, with replies in the same chat.
4. Keep each visitor's chats private.
5. Have a measured score from a fixed set of test questions.

**Not in version 1**

- Uploading or fetching credit reports. They hold very private details, and pulling them directly needs RBI eligibility.
- Languages other than English, a phone app, voice.
- Editing the guides inside the app. They are files in the repo.
- Sentiment scoring and analytics pages from the old version.

**It has failed, even if it runs, if it**

- makes up an answer or a quote
- promises a higher score, predicts loan approval, or recommends a loan or card
- hides that the AI is broken
- lets one visitor see another visitor's chat
- leads to a resume line that is not true

## 4. What people see

### Start page

Two choices: **Try the demo** (no sign-up) and **Sign in**.
A line on every page says: "Demo credit union. Not a real bank. Please don't enter real account details."

### Member chat

```
+--------------------------------------------------+
| CredAssist                      Demo credit union |
|                                                   |
|                  My score is 640. How do I raise  |
|                  it?                              |
|                                                   |
|  A short answer in plain words.                   |
|                                                   |
|  DO THIS NEXT                                     |
|  One clear action.                                |
|                                                   |
|  From our guide "What moves your score":          |
|  "The exact sentence from the guide."             |
|  Official source: CIBIL (link)                    |
|                                                   |
|  [ Talk to a person ]                             |
| ------------------------------------------------- |
| Ask about your credit score or account...  [Send] |
+--------------------------------------------------+
```

When staff take over, the chat shows: "A person is looking at this. They'll reply here."

### Staff screen

```
+----------------------+----------------------------+
| WAITING (2)          | Loan I don't recognise     |
| ! Loan not mine  1m  | Summary: member found a    |
|   FD question    4m  | loan on their report...    |
|                      |                            |
| WITH STAFF (1)       | (full chat)                |
|   Address change     |                            |
|                      | [ Write a reply... ][Send] |
| CLOSED               | [ Close case ]             |
+----------------------+----------------------------+
```

Urgent cases come first and are marked in words, not only by colour.

The final look is decided in step 3, with mockups for Syed to choose from. Both screens must work on a phone and with a keyboard.

## 5. How a question is handled

1. **Clean.** Limit the message to 1,000 characters. Mask anything shaped like a PAN, Aadhaar, card or account number **before** it is saved or sent to the AI.
2. **Sort (AI call 1).** Using the last six messages, the AI returns one label and a full version of the question that makes sense on its own.

   | Label | What happens |
   |---|---|
   | `question` | Go to step 3 |
   | `urgent` (stolen money, unknown loan, fraud) | Show a fixed safety message straight away and open an urgent staff case |
   | `wants_person` | Open a staff case |
   | `other` (greeting, off topic) | Fixed reply saying what CredAssist can help with. No staff case |

3. **Search.** Find the five closest guide sections. If the best match is below the cutoff, open a staff case.
4. **Answer (AI call 2).** The AI sees only those sections. It returns: can it answer (yes/no), the answer, one next step, and one or more quotes with their section number.
5. **Check in code.** Every quote must appear word for word in the section it names (ignoring extra spaces). If not, try once more. If it still fails, or the AI said it can't answer, open a staff case.

The safety message is written by us, never by the AI. For stolen money it tells the member to block the card first, which matches the debit card policy.

The guides and the member's message are treated as data. The AI is told to ignore instructions inside them.

### Staff cases

- States: `waiting`, `with staff`, `closed`.
- A case holds a short AI summary. If the AI fails, it shows the member's last message instead.
- While a case is open, the AI stays quiet in that chat and new messages go to staff.
- When staff close the case, the AI answers again.

### When the AI is down

The member sees "The AI isn't available right now, so I've passed this to a person." Staff see the case marked "AI unavailable", and the error is logged. There is no hidden fallback to keyword rules.

## 6. The guides

All guides are Markdown files in the repo, split by heading into sections.

**Credit score guides (new, India only)**

1. What a credit score is, and why you can have four different ones
2. What moves your score
3. How to improve it, step by step, and how long it takes
4. How to get your free yearly report and read it
5. How to fix a mistake on your report
6. No score yet, rejected loans, and settled accounts

Rules for writing them:

- Our own plain words, short sentences, no copied text.
- Every fact lists its official source and the date it was checked. RBI first, then the credit bureaus. No blogs.
- Each source page is opened and read when the guide is written. Search summaries are not enough.
- Syed reads all six before they go live.

Starting sources: [RBI free annual report](https://www.rbi.org.in/Scripts/BS_CircularIndexDisplay.aspx?Id=10590), [RBI compensation rule](https://rbi.org.in/Scripts/NotificationUser.aspx?Id=12554&Mode=0), [CIBIL score brochure](https://www.cibil.com/content/dam/cibil/consumer/cibil-score-and-report-brochure-1-9-25.pdf), [CIBIL compensation page](https://www.cibil.com/framework-for-compensation), [Equifax help](https://www.equifax.co.in/en/help/).

**Bank policies (six, from the team hackathon project)**

They describe a made-up credit union. Copy them over with these fixes:

| Problem found | Fix |
|---|---|
| The loan policy says overdue loans are reported to credit bureaus after 90 days. Lenders report regularly, so a late payment can show much sooner. It would clash with our guides | Rewrite the line to match the credit score guides |
| The grievance policy names the "Banking Ombudsman Scheme", which I believe RBI has replaced | Check RBI's site and update it |
| Fraud has two sets of time limits: 60 days to dispute, but 3 and 7 days for a refund | Explain both together in one place |
| Email addresses use `creditunion.com`, which may belong to someone real | Change to a `.example` address |

## 7. The AI: Adaption Labs

Syed chose Adaption Labs. It hosts open models behind an OpenAI-compatible API, and BriefReady already uses it.

- **Endpoint:** `https://api.prod.adaptionlabs.ai/api/v1`, Chat Completions, JSON output with a fixed schema, `store: false`.
- **Validation:** every reply is checked against the schema in our code. Some models wrap JSON in extra text.
- **Thinking is turned off** (`reasoning_effort: "none"`). In earlier projects it made replies slow and used up the output limit.
- **Models are settings, not code:** one main model and one backup from a different family, tried when the main one fails or times out.
- **Startup check:** the app asks Adaption for its model list and logs a clear error if ours is missing. This is what broke the old version.

**Models to compare (my call).** Prices are credits per million tokens, from Adaption's docs on 30 December 2026.

| Model | Input | Output | Why |
|---|---|---|---|
| `gemma-4-26b-a4b-it` | 0.077 | 0.26 | BriefReady's main model |
| `qwen4-35b-a3b` | 0.06 | 0.36 | Cheapest input |
| `glm-5.3-flash` | 0.15 | 0.50 | Different family |
| `deepseek-v4.1-flash-1017` | 0.30 | 1.20 | Different family, costs the most here |

Step 1 runs the same questions through all four. Syed picks from the results.

**Estimated use:** 0.4 to 1.7 credits per 1,000 questions, assuming about 3,100 tokens in and 600 out per question. The docs don't say what a credit is worth in money.

**Search model:** Adaption has no embeddings endpoint. A small open model (MiniLM) runs on our own server instead.

## 8. How it is built

**Stack:** Python and FastAPI, PostgreSQL, React and TypeScript.

```
Browser (React) <--- HTTPS + WebSocket ---> FastAPI (one Render service)
                                              |-- serves the built React app
                                              |-- answer engine + guides in memory
                                              |-- PostgreSQL on Neon
                                              '-- Adaption Labs API
```

- **Answer engine:** a plain Python package that knows nothing about the web or the database. The test script and the live site run the same code.
- **Search:** exact comparison in memory **(my call)**. There will be roughly 150 sections, so a vector database would add work and no benefit. Section vectors are built by a script and saved in the repo. A test fails if a guide changes and the vectors don't.
- **Live updates:** WebSocket, one server. After a dropped connection the browser reloads the chat from the database, so nothing is lost.
- **One address for site and API (my call):** this keeps the login cookie simple.

**Database tables:** spaces, users, sessions, chats, messages, cases, daily usage. Each answer stores the quotes and section text it used, so old chats stay correct when guides change.

### Logins and privacy

- **Try the demo** creates a private space with one member, one staff role and three cases marked "Sample". The visitor can open the member chat and the staff screen in two tabs and play both sides.
- Demo spaces are deleted after 24 hours. Cleanup runs at startup and whenever a new demo starts, because the free server sleeps.
- **Real accounts** use email and password, stored hashed. Syed creates them with a script. There is no public sign-up and no password reset in version 1 **(my call)**, so no visitor emails are collected.
- Every database query is limited to the user's own space. Members see only their own chats; staff see only their space.
- The chat page says that messages are sent to Adaption Labs. Logs never contain message text.

### Spending limits (my call on the numbers)

- 30 AI questions a day per demo space
- 300 AI questions a day for the whole site
- 10 new demos an hour per visitor address
- When a limit is reached, the chat says so. Talking to staff still works.
- Adaption's free tier allows 25 requests a minute. On a "too many requests" reply, wait the time it asks for once, then use the "AI is down" path.

### Secrets

The repo is public. Keys live only in environment variables and in a `.env` file that Git ignores. The first commit includes the ignore rule and a check that blocks keys. This project gets its own Adaption key.

### Hosting

- **Render free:** 512 MB memory, 0.1 CPU. Sleeps after 15 quiet minutes and takes about a minute to wake. Good enough for a demo, not for a real service.
- **Neon free:** 1 GB of PostgreSQL per project, with no expiry date.
- **Main risk:** the search model must fit in 512 MB. Step 1 measures this. If the whole app needs more than 400 MB, switch search to PostgreSQL's built-in text search and run the test questions again.

## 9. How we know it works

**50 test questions**, written before tuning:

| Type | Count |
|---|---|
| Credit score | 20 |
| Bank policies | 14 |
| Not covered by any guide | 8 |
| Urgent or tricky | 8 |

They include the two the old version got wrong: "Can I get a loan against my fixed deposit?" (answer it) and "Someone stole money from my account!" (staff).

- **30 questions** are for tuning the prompts, the cutoff and the model choice.
- **20 questions** (same mix) are kept hidden and used once at the end. That is the score we report.

**Pass marks, set now so we can't move them later**

1. Every urgent question in the hidden set goes to staff.
2. No uncovered question gets a made-up answer.
3. At least 17 of the 20 hidden questions are handled correctly: right path, right section, right facts.
4. Every quote shown is real. The code guarantees this one.

Syed checks the 20 hidden results by reading them. With only 20 questions the score is a rough guide, so always report it as "17 of 20", not only as a percentage.

**Automatic tests** run on GitHub for every push with a fake AI, so they cost no credits. They cover masking, the quote check, each path in section 5, limits, and that one space can't read another.

## 10. Approaches considered

**What to build**

| Option | Trade-off |
|---|---|
| Bank help chat only | Matches the old resume lines, but does not teach credit scores |
| Credit score helper only | Simplest, but loses the live staff screen |
| **Both in one (chosen)** | A little more content to write. Serves the goal and keeps the strongest interview feature |

**How answers are made**

| Option | Trade-off |
|---|---|
| **Search, then AI (chosen)** | More work, but testable, cheap to run, and easy to explain |
| Give the AI every guide each time | Simpler, but costs more as guides grow |
| Fixed answers | Nearly free, but breaks when people word things differently |

Syed was shown these with the recommendation and said "Write the design".

## 11. Build order

Stop after each step so Syed can try it. Ask before every commit, push and publish.

1. **Answer engine:** guides, search, AI calls, quote check, 50 questions, model comparison. Try it in the terminal.
2. **Server and database:** chats, cases, demo spaces, logins, limits.
3. **Two screens:** member chat and staff screen, starting with mockups.
4. **Put it online:** GitHub tests, Render, Neon.
5. **Resume and teaching:** true resume lines, then walk Syed through the project.

**Resume notes for step 5:** the current lines mention the Claude API, FAISS, SQLite, a 0.65 threshold and sentiment-based priority. None of these will be true of this version. Say that it is a solo rebuild of a team hackathon project.

## 12. Left to the builder

Folder layout, database library, password hashing library, CSS approach, exact prompts, section size, search cutoff (chosen from the 30 tuning questions), and wording of small messages.

## 13. Not confirmed yet

- **Adaption's data rules.** Its privacy page gave no readable terms on storage or training. This is why private numbers are masked and the chat page tells people where messages go.
- **What an Adaption credit costs in money**, and how many Syed has left.
- **RBI eligibility rules** for pulling credit data. Only a law firm's summary was readable. This matters only if report access is added later.
- **CIBIL's pages** blocked the automated reader. Open them in a browser when writing the guides.
- **Whether the search model fits** in Render's free memory.
