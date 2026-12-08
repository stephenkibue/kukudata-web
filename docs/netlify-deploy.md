# Hosting on Netlify

## Why the old app cannot go on Netlify

Netlify serves static files (HTML, CSS, JavaScript) and short-lived functions.
The old app is Streamlit, which needs a Python server that stays running and
holds an open connection to every visitor. Netlify has nowhere to run that.

So hosting on Netlify means the farmer app is rebuilt as a static single-page
app that talks to Supabase directly from the phone. That is also what makes
offline use and "stay signed in" possible. The Streamlit app stays where it is
(Streamlit Community Cloud) until the new app does everything it does.

## What is already set up

- `netlify.toml` — build command `npm run build`, output folder `dist`,
  functions folder `netlify/functions`, Node 22, the single-page-app redirect,
  cache rules and basic security headers. Netlify reads it automatically.
- `.env.example` — the names of the environment variables.

## Environment variables

| Name | Where | Value |
| --- | --- | --- |
| `VITE_SUPABASE_URL` | Netlify, and `.env.local` on the dev machine | Project URL |
| `VITE_SUPABASE_ANON_KEY` | Netlify, and `.env.local` | Publishable key |
| `VITE_SUPPORT_PHONE` | Netlify, and `.env.local` | The number farmers call for help |
| `SUPABASE_SERVICE_ROLE_KEY` | Netlify only, phase 5 only | Secret key. Never `VITE_`. Never in a file. |

Anything starting with `VITE_` is copied into the JavaScript every visitor
downloads. That is fine for the URL and the publishable key. It would be a
disaster for the secret key.

Production on Netlify uses the **live** Supabase project. `.env.local` and
deploy previews use the **test** project. Netlify can hold a different value
per deploy context: set the production value to live and the deploy-preview
value to test. If the dashboard does not offer that, put the test project's two
values under `[context.deploy-preview.environment]` in `netlify.toml` (they are
publishable, so committing them is safe) and keep the live values in the
dashboard.

## The credit budget (read this before pushing to main)

Netlify's free plan gives 300 credits a month and it is a hard limit. When the
credits are gone, every site on the account is paused and visitors see
"Site not available". Unused credits do not carry over.

| What | Cost |
| --- | --- |
| Production deploy | 15 credits each |
| Deploy preview, branch deploy, failed deploy, rollback | 0 |
| Bandwidth | 20 credits per GB |
| Web requests | 2 credits per 10,000 |
| Function compute | 10 credits per GB-hour |

Source: Netlify's "How credits work" page, read in December 2026. Check it
again before relying on the numbers:
https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/how-credits-work/

What this means in practice:

- 300 ÷ 15 = 20 production deploys a month if nothing else used a credit.
  Twenty pushes to `main` in a busy week would take the live app down for the
  rest of the month.
- **Work on a branch. Open a pull request. Review the free deploy preview.
  Merge to `main` when a phase is finished.** Aim for under 8 production
  deploys a month.
- Traffic is cheap at pilot size. Fifteen farmers opening the app daily is a
  few thousand requests and a few megabytes a month.
- A paused farmer app during a pilot would cost more than the USD 9 a month
  paid plan. If credits pass 200 in a month, tell Stephen.

## First deploy (steps for Stephen)

**Order matters.** The new app writes columns (eggs broken, consent, created
date) that exist only after `supabase/migration-09-rebuild.sql` has run. The
live database does not have them yet. So the first deploys are previews
against the test database, and production comes last:

1. **Previews first, test database only.** Connect Netlify to the repository
   (steps below). Set the deploy-preview values of the environment variables
   to the **test** project. Claude Code opens a draft pull request from its
   branch; Netlify builds a free preview link for it. Test on your phone.
2. **Migration 09 on live.** When the preview works, run
   `migration-09-rebuild.sql` in the **live** project's SQL Editor (it has
   already passed on the test project). The old Streamlit app keeps working.
3. **Production once.** Set the production values to the **live** project,
   then merge the pull request to `main`. One production deploy, 15 credits.

Menu names on Netlify change from time to time. If a label differs, look for
the closest match.

1. Go to netlify.com and sign up using "Sign up with GitHub".
2. Choose to add a new project and import an existing project from GitHub.
3. Authorise Netlify for GitHub. The repository is private, so on GitHub's
   permission screen pick "Only select repositories" and choose the KukuData
   repository. (A missing private-repository permission is what blocked the
   Streamlit deploy in October.)
4. Netlify shows the build settings from `netlify.toml`. Leave them. The
   production branch is `main`.
5. Open the environment variables section and add `VITE_SUPABASE_URL`,
   `VITE_SUPABASE_ANON_KEY` and `VITE_SUPPORT_PHONE`. For each, give the
   **deploy previews** context the test project's value. Leave production
   empty (or set it to the live values only at step 3 of the order above).
   Type or paste them into Netlify's own form. Do not paste them into a chat.
6. If Netlify deploys `main` straight away, let it. `main` holds no app yet, so
   the build fails, and a failed deploy costs no credits.
7. Open the preview link from the pull request on a phone. Sign up with a new
   test account. Nothing here touches the live database.
8. After production goes live (order step 3): rename the site in its domain
   settings to something like `kukudata.netlify.app` if the name is free, then
   sign in with an existing account. Batches farmers created themselves in the
   old app will be there. Batches the operator console created on a farmer's
   behalf have no owner and will not appear.

## After the first deploy

- **Supabase:** in Authentication settings, confirm "Confirm email" is off.
  Password sign-in needs no redirect addresses.
- **A custom domain** (for example app.kukudata.co.ke) can be added later in
  Netlify's domain settings. Netlify issues the HTTPS certificate itself.
  Settle who owns `kukudata.app` first (see data-model.md).
- **The old app:** keep `kukudata.streamlit.app` running until the new app has
  been used by real farmers for two weeks. Then take it down from the
  Streamlit dashboard so there is one address, not two.
- **The operator console:** keeps running on Stephen's laptop
  (`streamlit run operator_app.py --server.port 8502` from the legacy folder)
  until phase 5.
