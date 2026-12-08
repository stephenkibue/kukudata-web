# First message for Claude Code

Paste everything below the line as your first message.

---

You are taking over KukuData, a record book for Kenyan chicken farmers. I am
Stephen, the founder. I am not technical, so explain things in plain English
and give me one step at a time when I have to do something myself.

The project instructions are in `CLAUDE.md`. The full specification is in
`docs/`. The old app is in `legacy/` for reference only.

Please do this, in order:

1. Read `CLAUDE.md`, then every file in `docs/`, then
   `reference/calc_reference.py`. Skim `legacy/streamlit/db.py` and `ui.py` so
   you know what the old app did.

2. Tell me, in a short list, anything in the specification that is unclear,
   contradicts itself, or that you think is a mistake. Do not start building
   until I have answered.

3. Walk me through setting up a test database: a second Supabase project, the
   two SQL files in `supabase/`, and turning email confirmation off. One step
   at a time. I will put the test project's address and publishable key into
   `.env.local` myself. Do not ask me to paste them here.

4. Do phase 0 from `CLAUDE.md`: set up the project, port the calculations to
   `src/domain/`, and make all 24 cases in `reference/golden-cases.json` pass.
   Show me the test results.

5. Then phase 1, the daily loop, on a branch. When it works, walk me through
   the first Netlify deploy using `docs/netlify-deploy.md`.

Stop after phase 1 and tell me what you built, what you left out, and what I
should test on my phone. Do not start phase 2 until I say so.

Rules I care about most: never touch the live database, never put the secret
key anywhere near the browser code, and do not merge to `main` more than you
need to, because each production deploy costs Netlify credits.
