# Acceptance tests: what must not come back

A code review in November 2026 ran the old app against a simulated database and
confirmed the faults below. Each is a test the rebuild must pass. "Golden case"
names refer to `reference/golden-cases.json`.

## Wrong numbers

| # | Old behaviour | Evidence | Required behaviour | Test |
| --- | --- | --- | --- | --- |
| 1 | Latest weight was picked by time saved | Editing a note on day 21 moved FCR from 2.11 to 4.07 | Latest weight is from the latest log date with a weight | Golden case "latest weight by date, not by save order": FCR 2.108 |
| 2 | The FCR page ignored birds already sold | Dashboard 1.59, FCR page 7.95 for the same batch | One FCR function used everywhere | Golden case "FCR after selling 80 of 100 birds": 1.591 |
| 3 | The FCR page used a fixed KSh 4,100 feed price | KSh 130 per kg gained shown, KSh 143 at the batch price | Costs use the cost stored on each day | Same case: 143.18 |
| 4 | "Replace today's record" reset fields to zero | A day with 3 deaths, 5 sold and 35 kg feed came back as 0, 0, 0 | Editing a day opens the form with every saved value | UI test: save a day, reopen it, save without touching it, values unchanged |
| 5 | Closed batches kept ageing | Closed on day 40, later read day 141 and 28% complete | Day number and records-kept freeze at the closing date | Golden case "closed batch read 30 days later": day 40, 100% |
| 6 | Skipped vaccines counted as done | 8 of 8 skipped showed 100% | Only "Given" counts. Nothing due shows no percentage. | Two vaccination golden cases: 33.3 and null |
| 7 | Every egg collected counted as money earned | 250 eggs logged showed KSh 3,750 earned with no sale | Value is on saleable eggs and is labelled an estimate | Golden case "layers: estimate on saleable eggs" |
| 8 | Housing was charged per batch whatever its length | A 6-week and a 60-week batch each carried KSh 11,667 | Housing is charged by time in the house | Two housing golden cases: 2,759.75 and 6,373.72 |

## Claims removed

| Old claim | Problem | Required |
| --- | --- | --- |
| "Poultry Regulations 2023 readiness" seal | The regulations were a draft, never found gazetted. The seal only counted days logged. | No seal. Show "days recorded" as a plain count. |
| "Bank report", "dossier", "compliance" | Self-reported, editable, never seen by a lender | "Flock summary", with the not-independently-checked line |
| Vaccination schedule shown as fact | No vet review | The notice in domain-rules.md on every schedule view |
| "Fill with sample data" in the operator console | One click wrote invented records into a real account | Nothing in the admin area writes sample data |

## Security and privacy

| Old state | Required | Test |
| --- | --- | --- |
| The farmer app held the secret key and fell back to it | The secret key is absent from the client bundle | Search the built `dist/` for the key name and for `service_role`: no match |
| A farmer could change their own subscription columns | Blocked by migration 09 | `supabase/tests/access-rules.sql`, T2 and T3 |
| No consent at sign-up | Consent tick required, time and version stored | Sign-up without the tick cannot be submitted |
| No notice of where data is stored | Named in the consent text | Stephen confirms the region first |
| One shared operator PIN | Named operator accounts in `operators` | A non-operator calling the admin function gets 403 |

## Platform

| Old state | Required | Test |
| --- | --- | --- |
| Signed out on every refresh | Stays signed in | Reload the page: still on Today |
| 28 database calls to draw one page with 3 batches | One request loads a farmer's data | Count requests in the network panel on first load |
| Server clock in UTC: greeting and "today" 3 hours behind | Africa/Nairobi everywhere | Unit test: 01:30 Nairobi time is still that Nairobi date |
| Feed in half-bag steps | Feed in kilos | 34.5 kg can be entered and is stored as 34.5 |
| No offline use | Daily record saves with no network and syncs later | Phase 2: airplane mode, save, reconnect, record is in the database once |
| Buttons invisible in dark mode | Readable in the phone's light and dark settings, or light is forced | Check both |
| No automated tests kept | Tests live in the repository and run on every commit | `npm test` |

## Bugs fixed earlier that must stay fixed

- A day with no weight is NULL, not 0 and not NaN. Loading it into a form must
  not crash or show a weight.
- Selling birds reduces birds alive. It does not change mortality %.
- An account with no `farmers` row is repaired at sign-in, before any save.
- "Never logged" and "gone quiet" are counted separately.
