# CredAssist Step 3: The two screens

**Goal:** the member chat and the staff screen from design section 4, working on a phone and with a keyboard.

**Spec:** [design](../specs/2026-12-30-credassist-design.md), sections 4 and 8.

## Choices

- React and TypeScript, built with Vite, in `web/`. No UI library and no router: three views picked from the address path.
- Plain CSS with a few variables, in the style Syed picks from `docs/mockups/options.html`.
- The pages only call the step 2 routes. After a `changed` message on the socket they reload.
- FastAPI serves the built files, so there is one address.

## Views

| Path | What it shows |
|---|---|
| `/` | "Try the demo", "Sign in", and the demo warning |
| `/chat` | the member chat |
| `/staff` | the case list and one case |

## Tasks

1. Set up Vite, the shared fetch and socket helpers, and the start page with sign in.
2. Member chat: messages, next step, quote with source link, "Talk to a person", the note that messages go to Adaption Labs.
3. Staff screen: cases with urgent marked in words, summary, chat, reply, close.
4. Phone layout, keyboard use, focus, screen reader labels. Add the web build to the Dockerfile.

## Done when

The type check and build pass, and in the browser a demo visitor can ask as the member in one tab and reply as staff in another, on a desktop and a phone width.
