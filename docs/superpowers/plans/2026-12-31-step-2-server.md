# CredAssist Step 2: Server and database

**Goal:** the answer engine behind a web API with chats, staff cases, demo spaces, logins and limits.

**Spec:** [design](../specs/2026-12-30-credassist-design.md), sections 4, 5 and 8.

## Choices

- A separate package, `server/`. The `credassist` engine stays free of web and database code.
- PostgreSQL through `psycopg`, with plain SQL in `server/schema.sql`. No ORM.
- Passwords are hashed with `hashlib.scrypt` from the standard library. No extra package.
- The session cookie holds a random token. The database holds only its SHA-256.
- Cookie is `HttpOnly`, `SameSite=Lax`, and `Secure` online. Changes and WebSockets check the `Origin` header.
- Tests use a real PostgreSQL in Docker (`postgres:17-alpine`) and a fake AI.

## Files

```
server/schema.sql   tables
server/db.py        connection pool and every SQL query, each one limited to a space
server/auth.py      password hashing, sessions
server/chat.py      what happens when a member or staff sends a message
server/demo.py      create a demo space, delete old ones
server/limits.py    daily and hourly limits
server/live.py      WebSocket connections
server/app.py       routes, serves the built web app
scripts/create_user.py
tests/test_server_*.py
```

## Tasks

1. **Schema and queries.** Tables: spaces, users, sessions, chats, messages, cases, usage. Test: a user of one space cannot read another space's chats or cases; a member cannot read another member's chat.
2. **Logins.** Sign in, sign out, who am I, create_user script. Test: wrong password, expired session, password never stored in plain text.
3. **Chat and cases.** Member message goes to the engine, or to staff while a case is open. Staff reply and close. Stored messages are masked and keep their quotes. Test each path of design section 5, including "AI is down" and the case summary falling back to the last message.
4. **Demo and limits.** "Try the demo" makes one member, one staff role and three cases marked Sample. Delete after 24 hours. 30 AI questions a day per demo space, 300 a day for the site, 10 new demos an hour per address. Test each limit and that talking to staff still works.
5. **Live updates.** A WebSocket per signed-in user; after reconnect the page reloads from the database. Test that events reach only the right space and the right member.

## Done when

All tests pass against real PostgreSQL, and a script can create a demo, ask as the member and reply as staff.
