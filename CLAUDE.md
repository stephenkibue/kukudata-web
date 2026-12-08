# KukuData — project instructions for Claude Code

KukuData is a daily record book for Kenyan chicken farmers. A farmer logs feed,
deaths, eggs and sales in under 30 seconds on a phone, and the app tells them
what each egg costs or whether a batch paid. You are rebuilding it as a
phone-first web app hosted on Netlify, on the existing Supabase database.

## Who you are working with

Stephen Kibue is the founder. He is non-technical and works alone.

- Explain what you did and why in plain English. No jargon without a definition.
- When he must do something by hand (Supabase, Netlify, GitHub), give one
  numbered step at a time and say what he should see after each.
- Ask before anything destructive or hard to undo. Never guess at a secret.
- He is on Windows. Commands for him must work in Command Prompt.
- Challenge a weak idea instead of building it. He has asked for that.

## Read these before writing code

1. `docs/product-spec.md` — screens, flows, words on the screen.
2. `docs/domain-rules.md` — every formula, constant and validation rule.
3. `docs/data-model.md` — tables, access rules, sign-in scheme.
4. `docs/acceptance-tests.md` — defects in the old app that must not come back.
5. `docs/design.md` — colours, type, tone.
6. `docs/netlify-deploy.md` — hosting, environment variables, credit budget.
7. `docs/business-context.md` — why the product is shaped this way.

`legacy/` is the old Streamlit app. Read it to understand behaviour. Do not
copy its calculations: eight of them are wrong. `reference/calc_reference.py`
is the rulebook for numbers and `reference/golden-cases.json` is the test data.

## Stack (decided)

- Vite + React + TypeScript in strict mode. A static single-page app.
- Tailwind CSS. Design tokens from `docs/design.md` as CSS variables.
- `@supabase/supabase-js` for sign-in and data. Sessions persist in the browser.
- IndexedDB (Dexie) for the offline outbox and the cached copy of a farmer's data.
- `vite-plugin-pwa` so the app installs to the home screen and opens offline.
- Vitest for unit tests. Add Playwright only when a flow needs it.
- Netlify for hosting. Netlify Functions only for the admin area (phase 5).

Use current stable versions and check each library's documentation before you
rely on an API. Do not add a library when 30 lines of code will do.

## Layout

```
src/domain/      pure functions: no React, no Supabase, no Date.now(). Fully tested.
src/data/        Supabase queries, offline outbox, sync
src/screens/     one folder per screen
src/components/  shared UI
src/i18n/        en.ts, sw.ts — every user-facing string lives here
netlify/functions/  server code that needs the secret key (phase 5 only)
supabase/        SQL. You write it; Stephen runs it.
```

## Commands

- `npm run dev` — local app
- `npm test` — unit tests. Must pass before every commit.
- `npm run typecheck` and `npm run lint` — must pass before every commit.
- `npm run build` — what Netlify runs. Output in `dist/`.

## Rules that are never broken

**Secrets**
- The Supabase secret (service role) key never appears in `src/`, in any
  variable starting with `VITE_`, in a commit, or in chat. It exists only as a
  Netlify environment variable read by a function.
- The browser uses the publishable (anon) key only. Row Level Security is what
  protects farmers from each other. Never work around it.
- `.env.local` is gitignored. Never commit it. Never ask Stephen to paste a key
  into the conversation: tell him which file or settings page to put it in.

**The live database**
- The live Supabase project holds real accounts. Never run SQL against it and
  never point tests at it. Develop against a separate test project.
- Schema changes are new numbered files in `supabase/`, additive only, written
  so the old Streamlit app keeps working. Stephen runs them after you explain them.
- Existing accounts must keep working. Sign-in maps a phone number to
  `<2547XXXXXXXX>@phone.kukudata.app`. Keep that mapping exactly
  (`docs/data-model.md`).

**Numbers**
- Every calculation lives in `src/domain/` and is covered by
  `reference/golden-cases.json`. If a number on screen is not produced by a
  tested domain function, it is a bug.
- Store raw observations. Compute ratios on read. Never store a derived figure.
- "Today" is the date in Africa/Nairobi, on every screen and in every query.
- A blank measurement is blank. Never default a weight, a price or a count to
  a target or an average.

**Claims**
- Do not call anything a "bank report", "compliance" or "regulation ready".
  The report is a "flock summary". No lender has accepted it.
- Egg income is an estimate until sales are recorded. Label it "estimated".
- Vaccination schedules are unreviewed. Show the notice in
  `docs/domain-rules.md` wherever a schedule appears. Never present the app as
  veterinary advice.
- Practice (sample) data lives in memory only. It is never written to the
  database and never appears in a report or the admin area.

**The farmer's experience**
- Design for a 360 px wide Android phone in sunlight, on a slow connection.
- Touch targets at least 44 px. Inputs at least 16 px text. One column.
- The app opens on today's record. Saving a day takes one screen.
- Plain words. No "FCR", "compliance", "dossier" or "dashboard" in the farmer
  app without a plain explanation beside it.
- Every string goes through `src/i18n/`. English first, Swahili beside it.
  Mark Swahili you are unsure of with `// REVIEW` for Stephen.
- Colour is never the only signal. Pair it with a word or an icon.

**Netlify credits**
- The free plan has a small monthly credit allowance and each production
  deploy spends some of it (`docs/netlify-deploy.md`). Work on a branch. Use
  deploy previews, which are free. Merge to `main` once per finished phase.

## Build order

Finish a phase, show Stephen, then start the next. Do not start phase 3 before
phase 1 is in a farmer's hands.

0. **Foundation.** Scaffold. Port `reference/calc_reference.py` to
   `src/domain/` and pass every golden case. Netlify config builds.
1. **The daily loop.** Sign up with consent, sign in, stay signed in. Create a
   batch, with its prices. Today's record, with a Today / Yesterday switch.
   Three tabs (Today, Batches, More); Money waits for phase 3. One sentence
   of insight. Practice mode. Deployed.
2. **Works without signal.** Offline outbox for the daily record. Installable.
3. **The rest of the farmer app.** Fix an earlier day. Vaccinations due.
   Costs and profit. Edit, close, reopen, delete a batch. Export records.
4. **Flock summary** a farmer can share, built to the list in the spec.
5. **Admin area** to replace the Streamlit operator console. Needs a Netlify
   Function, the `operators` table and the secret key on the server only.

Not in scope until Stephen asks: payments, SMS or WhatsApp reminders, phone
number verification, the symptom checker, a marketplace, a native app.

## Definition of done for any change

- Unit tests, typecheck and lint pass.
- Works at 360 px wide and with the network switched off where the spec says so.
- No new string outside `src/i18n/`. No secret in the diff.
- You have told Stephen in two or three plain sentences what changed and what,
  if anything, he must do.
