# CredAssist Step 4: Put it online

**Goal:** a public link where a visitor can press "Try the demo".

**Spec:** [design](../specs/2026-12-30-credassist-design.md), sections 8 and 9.

## Before anything goes online

1. Syed reads the six credit score guides.
2. Decide on the old tax and Aadhaar claims in the bank policies (see `docs/research/`).
3. A fresh reviewer checks the whole project, and real problems are fixed.

## Tasks

1. **Tests on GitHub.** `.github/workflows/test.yml` runs the tests against PostgreSQL and builds the web app, on every push. No key is needed.
2. **Render settings.** `render.yaml` describes one free Docker service in Singapore. Secrets are typed into Render, never stored in the repo.
3. **Behind a proxy.** Read the visitor's address from the proxy headers, and also limit sign-in tries per email, because that address can be faked.
4. **Accounts (Syed).** A Neon database, a Render account, and a new Adaption key just for this project.
5. **Push** to `SyedMsidsm/CredAssist`, after Syed says yes.
6. **Check the live link:** demo, a question, a staff reply, and the memory and start-up time.

## Done when

A visitor can use the demo on the public link, and the tests pass on GitHub.
