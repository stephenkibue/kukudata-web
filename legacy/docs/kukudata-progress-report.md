# KukuData — where the project stands

*Summary as of 12 August 2026. Started 22 July 2026.*

---

## The short version

Three weeks ago this was an idea described in a paragraph. It is now a working
two-app poultry management platform running against a real cloud database, with
farmer accounts, cost and profit tracking, an operator console, and a brand.

The one thing it doesn't yet have is a farmer using it.

---

## What exists now

### Two applications, 3,500 lines of tested code

| File | Lines | What it is |
|---|---|---|
| `app.py` | 409 | The farmer app — sign-up, sign-in, daily logging |
| `operator_app.py` | 424 | Your staff console — alerts, farmers, pilot metrics |
| `ui.py` | 1,296 | Everything both apps draw, shared so fixes land in both |
| `db.py` | 1,402 | All database access and business logic |

They run separately, on separate ports, sharing one Supabase database. A farmer
never sees a screen that could show them someone else's data.

### What a farmer can do

- Sign up with a phone number or email plus a password, no SMS cost
- Add flocks — layers, broilers, or kienyeji — with breed-appropriate defaults
- Log each day: deaths, eggs, feed, weights, bird sales, notes
- Correct or delete any past day's record
- Edit or close a batch, or delete one created in error
- See mortality against target, feed cost per egg, FCR for broilers
- Track profit properly — feed, chicks, vaccines, labour, and a share of housing
- See a vaccination schedule generated from their flock's breed and age
- Produce a bank-ready compliance report
- Export every record they've entered as a CSV they keep
- Explore three fully working example flocks before adding their own
- Change their own password

### What you can do as operator

- See every farmer and every batch across the whole database
- An **alerts page** — mortality over target, overdue vaccinations, flocks
  losing money, farmers who've gone quiet — sorted most urgent first
- A **farmers page** showing who last logged anything, quietest first
- A **pilot page** — signed up, still active, gone quiet, never logged
- Reset a locked-out farmer's password and read it to them over the phone
- Download everything as CSV

### The infrastructure

- **Supabase (Postgres)** with 7 tables, Row Level Security, and 8 migrations
- **GitHub** with the full history, secrets correctly excluded
- **Brand** — name, logo, wordmark, palette, typography, voice, social bios

---

## The path it took

Worth recording, because the detours were where most of the learning happened.

**Week 1 — deciding what was real.** The original plan was a full SaaS launching
in August with tiered subscriptions and M-Pesa billing. That plan assumed a
team. When it turned out to be one non-technical person, the honest answer was
that M-Pesa integration alone needs business registration and weeks of
Safaricom approval. Scope was cut to something achievable.

**Week 1 — a false start, kept.** A bilingual English/Swahili HTML tool was
built as a concierge-model field tool. It still exists and still works. It was
superseded, but it shaped what came after.

**Week 2 — the rebuild.** A Streamlit app with a distinct visual identity, then
a decision to stop maintaining two disconnected prototypes and put everything on
one real backend. An architecture document was written, reviewed against four
other AI tools' opinions, corrected where they were wrong, and adopted where
they were right.

**Week 2 — first deployment to a real database.** Supabase set up, schema
created, and then a run of genuine bugs found by actually running it rather than
reading it.

**Week 3 — the app grew up.** Farmer accounts. Practice mode. Profit split by
how each breed actually earns. Costs beyond feed. The operator console. Six
farmer-side fixes. A rebuilt daily entry form.

---

## Bugs found and fixed

These matter more than the feature list, because each would have produced wrong
numbers a farmer might have acted on.

| Bug | Why it mattered |
|---|---|
| Duplicate same-day entries corrupted FCR | Showed an FCR of 19.94 against a 1.60 target — meaningless, alarming |
| Breed and status values mismatched the database | Every flock creation silently failed |
| Sold birds counted as still alive | Sell 80 of 100 broilers and the app still showed 100 |
| FCR ballooned after any sale | Held steady at 1.51 after the fix; would have jumped to ~7.5 |
| Weight defaulted to the target | A farmer who didn't weigh anything silently recorded a perfect weight |
| `NaN` from an unweighed day crashed the correction form | A real crash on a common action |
| Demo data was implausible | 102% hen-day lay rate — physically impossible |
| Farmers who never logged counted as "gone quiet" | Two very different problems, needing different responses |

Several of these were only found because the demo data work forced a close look
at the arithmetic. Building a believable example turned out to be a good way of
auditing the real thing.

---

## Things that were decided carefully

A few choices where the obvious option was rejected for a reason:

**Practice mode writes nothing to the database.** New farmers get three fully
explorable example flocks, held in memory. Sample rows written into a real
account are exactly the kind of thing that survives a buggy cleanup and turns up
in a bank report months later.

**FCR is broiler-only.** For a laying hen, feed becomes eggs, not body weight —
her FCR would look alarming while she performed well. Laying breeds get feed
cost per egg instead, which is directly comparable to the egg price.

**Profit is split by how each bird earns.** Summing a broiler's one-off sale
into the same daily line as a layer's steady eggs made both unreadable.

**Meat prices for kienyeji and spent hens are left blank.** They vary too much
by buyer and season for a default to be honest, and a wrong default silently
inflates revenue a farmer might act on.

**Weight is only recorded if the farmer says they measured it.** A blank is
honest; an invented measurement is not.

**Password reset goes through you, not email.** Most farmers sign up with a
phone number, stored as a synthetic address that receives no mail. A reset email
would vanish silently — worse than no reset at all.

---

## What the research established

Market figures gathered along the way, which now sit behind the app's defaults:

- Layer eggs ~15 KSh each; improved kienyeji eggs 23–28 KSh
- Broiler meat ~400 KSh/kg at farm gate
- Broilers mature in **6 weeks**, not 4 months — corrected an assumption that
  would have tripled every feed projection
- Chicks: ~105 KSh broiler, ~150 layer, ~110 kienyeji
- Full lifetime vaccination ~50 KSh per bird, against up to 1,500 KSh for a lost
  mature bird
- Feed: layers mash ~3,900/bag, broiler feed ~4,500/bag

And the sobering one: **Kenyan poultry margins are genuinely tight.** Once
labour is properly counted, small flocks can be loss-making. Scale is what makes
layers work — per-bird profit roughly doubles between 200 and 500 birds.

---

## What isn't done

Stated plainly, because a summary that only lists wins isn't useful.

**Not deployed.** The app runs on your laptop. No farmer can reach it. This
blocks everything else and is roughly half an hour of work.

**No users.** Zero farmers have used this. Every design decision is still a
hypothesis.

**No offline support.** Streamlit can't do it. If field connectivity turns out to
matter, it needs a separate companion app — deliberately deferred until a real
farmer says it's a problem.

**Still outstanding:** multi-farm support, Swahili, photos, notifications, the
symptom checker from the original HTML tool.

**Untested against reality:** the vaccination schedule has never been checked by
a vet, the cost defaults have never been checked against a real farmer's books,
and nobody has watched a farmer use the app unaided.

---

## The honest assessment

The product is further along than most projects at this stage. It's tested,
the arithmetic reconciles, the security boundaries hold, and the design
decisions have reasons behind them rather than being accidents.

The risk is the opposite of the usual one. This isn't a project that needs more
building — it's one that has been building for three weeks without a single
piece of contact with a real farmer. Every feature added from here without user
contact is a guess, and guesses compound.

The highest-value hour available is not writing code. It's deploying the app and
watching one person who keeps chickens try to use it without help.
