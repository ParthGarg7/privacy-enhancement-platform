> **Status note (see `07_implementation_status.md`):** this document records the
> *design-phase* reasoning for auth and realtime. The JWT/Argon2id/Redis-blacklist auth design
> below was built as described. The WebSocket plan was **not** built — the final project has no
> live/two-way channel (no admin dashboard watching a live event feed, no job cancellation over
> a socket). Every admin interaction (e.g. editing the Mode 1 access-control matrix) is a normal
> REST call instead. The reasoning below is kept for the project report; treat the WebSocket
> sections as a decision that was reconsidered and dropped, not as shipped behaviour.

---

# Auth, WebSockets & Secrets Management

## Auth Strategy: JWT

- **Access token**: short-lived (15–30 min), sent as `Authorization: Bearer <token>` on every
  REST request. Contains `user_id`, `org_id`, `role(s)` as claims.
- **Refresh token**: longer-lived (7 days), stored as an httpOnly cookie (not accessible to JS -
  protects against XSS token theft). Used only to get a new access token.
- **Why JWT over server-side sessions**: FastAPI (backend) and React (frontend) are separate
  processes, possibly on different ports/containers during dev and different domains in
  deployment. JWT is stateless - the backend doesn't need to look up a session store on every
  request (though we do check a Redis blacklist for revoked tokens - see below).
- **Password hashing**: Argon2id (preferred) or bcrypt - never reversible encryption. (SRS
  §4.2 explicitly requires this.)
- **Revocation**: on logout, the access token's JTI (unique ID) gets added to a Redis blacklist
  with a TTL matching its remaining lifetime. Every protected request checks "is this token's
  JTI blacklisted?" - cheap Redis lookup, auto-expires, so the blacklist never grows unbounded.

## WebSockets (chosen over SSE)

**Why WebSocket, not Server-Sent Events:**
SSE is one-directional - server pushes to browser, browser can't talk back on the same
connection. This project needs two-way live interaction, not just a feed:
- Admin dashboard watches live security events as they happen (server → client - SSE could do
  this alone)
- Admin can **cancel a running transformation job** from the dashboard (client → server - SSE
  cannot do this; would need a separate REST call anyway, defeating the "live" part)
- Future real-time collaboration (e.g. Placement Officer and Registrar both reviewing a release
  candidate at once) benefits from a persistent two-way channel

So: WebSocket is the one choice that covers both directions without bolting a second mechanism
onto SSE.

**How auth works over WebSocket** (the part that's easy to get wrong):
Regular HTTP requests attach the JWT in a header. A WebSocket handshake can carry an `Authorization`
header too, but many browser WebSocket clients / proxies don't support custom headers on the
initial handshake reliably. The reliable pattern:

1. Client connects to `wss://.../ws?token=<access_token>` (token as a query param) **or**
2. Client connects, then immediately sends a first message `{"type": "auth", "token": "..."}`
   before anything else is processed

We'll use **option 2** (auth-as-first-message) - it avoids putting a token in a URL (which can
leak into server logs), which matters for a project built around *not* leaking sensitive values
anywhere. The backend validates the token once at connection time, attaches `user_id`/`role` to
that connection's context, and the connection manager (`websockets/connection_manager.py`) only
broadcasts events to connections whose role is permitted to see that event type (e.g. only
Admin-role connections get full audit events).

**Where Redis fits in**: the backend writes events to the `security_events` table (Postgres/
SQLite - permanent) *and* publishes the same event to a Redis pub/sub channel. The WebSocket
connection manager subscribes to that channel and pushes to connected browsers. This way, if you
later scale to multiple backend worker processes, any of them can publish and any connected
client still gets the event - Redis is the shared messaging layer between workers.

## Secrets & Environment Variables - explained simply

Think of your project needing a few "house keys" to work: a database password, a secret key
that signs login tokens, maybe a Redis password.

- You never **tape the key to the front door** → never write a password directly inside a code
  file.
- Instead, keys sit in a **key holder by the door that only people living in the house can see**
  → a `.env` file: one file, at the project root, holding all real secret values as
  `KEY=value` lines.
- You put a "do not photograph this" sign on the key holder → `.env` is listed in `.gitignore`,
  so Git never uploads it to GitHub, ever.
- You give a roommate a **copy of the keys' shapes, not the actual keys** → a `.env.example`
  file, committed to GitHub, with the same variable names but fake/placeholder values:
  ```
  DATABASE_URL=postgresql://user:password@localhost:5432/dbname
  JWT_SECRET_KEY=replace-with-a-real-random-secret
  REDIS_URL=redis://localhost:6379/0
  ```
  Anyone cloning the repo copies this to their own `.env` and fills in real values - they know
  *what's needed* without ever seeing *your* real secrets.
- Later, when the project moves to a real server (deployment) or GitHub Actions runs tests
  automatically, there's a **professional key safe** → GitHub Actions "Secrets" settings, or the
  hosting provider's own secrets manager. Real values live there, injected as environment
  variables at runtime - never written into any file at all at that point.

**The one rule that matters most: `.env` is created locally by each person, never committed.
`.env.example` is committed. If you ever see a real password inside a file that's about to be
`git add`-ed, stop and move it to `.env` first.**
