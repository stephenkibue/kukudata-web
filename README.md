# KukuData — handoff bundle for the rebuild

This folder is everything Claude Code needs to rebuild KukuData as a phone-first
web app on Netlify. It was prepared on 8 December 2026 from five months of work:
the Streamlit app, the database, the brand and marketing documents, and a code
review that found what to keep and what to fix.

**Stephen: start with "How to hand this to Claude Code" below.**

## What is in here

| Path | What it is |
| --- | --- |
| `CLAUDE.md` | The standing instructions. Claude Code reads this file by itself at the start of every session. |
| `KICKOFF-PROMPT.md` | The first message to paste into Claude Code. |
| `docs/` | The specification: screens, rules, data, tests, design, hosting, business context. |
| `reference/` | The corrected calculations as runnable code, with 24 test cases and their expected answers. |
| `supabase/` | The database as it is today, the one new migration, and tests for the access rules. |
| `netlify.toml`, `.env.example`, `.gitignore` | Hosting and safety settings, ready to use. |
| `brand/` | Icon and wordmark. |
| `legacy/` | The old work, kept for reference: the Streamlit apps, the SQL as originally run, the August to October documents, and two HTML prototypes. |

There are no passwords or keys anywhere in this folder.

## How to hand this to Claude Code

1. **Make a new private repository on GitHub**, for example `kukudata-web`.
   Keep the old `Kukudataa` repository as it is: the live Streamlit app deploys
   from it.
2. **Put this folder's contents in it.** Unzip, then upload everything,
   including the files whose names start with a dot (`.gitignore`,
   `.env.example`). `CLAUDE.md` must sit at the top level of the repository.
3. **Open the repository in Claude Code.** The Claude desktop app has Claude
   Code built in and needs no terminal. If you prefer the terminal on Windows,
   the install command for PowerShell is `irm https://claude.ai/install.ps1 | iex`,
   then run `claude` inside the folder.
4. **Paste the text from `KICKOFF-PROMPT.md`** as your first message.
5. **Answer its questions.** It will ask you for a few things only you can do.
   They are listed in `docs/business-context.md` under "Things only Stephen
   can do".

Claude Code documentation: https://code.claude.com/docs/en/overview

## Three rules for you while it builds

- **Never paste a key or password into the chat.** Put keys only into Supabase,
  Netlify or the `.env.local` file when asked. This went wrong twice earlier
  in the project and both keys had to be replaced.
- **Ask for a test database first.** The live database has real accounts.
  Claude Code is told not to touch it. Hold it to that.
- **Merge to `main` rarely.** Each production deploy on Netlify's free plan
  costs 15 of 300 monthly credits, and the site is paused when they run out.
  Preview deploys are free.

## What was checked before this was handed over

- The 12 calculation cases and 12 validation cases were produced by running
  `reference/calc_reference.py`. Several were checked by hand.
- `supabase/schema-current.sql` was built in PostgreSQL 16 and compared with a
  database built from the original scripts: same 7 tables, same 55
  constraints, indexes and policies.
- `supabase/migration-09-rebuild.sql` was run on both, twice, and the access
  rules were tested as a signed-in farmer (12 checks).
- That testing used a local PostgreSQL with stand-ins for Supabase's roles. It
  was not run on Supabase itself. Run it on the test project first.

## What was not done

- No line of the new app is written. The stack is chosen and specified; the
  building is Claude Code's job.
- The vaccination schedules are still unreviewed by a vet.
- The Supabase region and the ownership of `kukudata.app` are still unknown.
- If the `Kukudataa` repository on GitHub has changes made after 8 October
  2026, they are not in `legacy/`. Tell Claude Code, and treat GitHub as the
  truth for the old app.
