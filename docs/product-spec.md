# Product spec

The product goal is one sentence: **a farmer saves today's record in under 30
seconds, one-handed, and gets back one number that is about money.**

Everything else on this page serves that or waits.

## The user

- First segment: layer farmers keeping 300 to 2,000 hens near towns.
  Second: broiler farmers on six-week batches. Third: kienyeji (improved
  indigenous birds kept for both eggs and meat).
- Mid-range Android phone, Chrome, patchy signal in the chicken house.
- Comfortable with M-Pesa and WhatsApp. Not comfortable with dashboards.
- English and Swahili. Counts eggs in trays of 30. Buys feed in 50 kg and
  70 kg bags, feeds by the kilo or the scoop.

## Navigation

Four tabs at the bottom, thumb reach. Nothing in a side menu.

**Phase 1 shows three tabs: Today, Batches, More.** Money appears in phase 3,
when there is something on it. In phase 1, More holds only language, change
password and sign out. A tab that says "coming soon" wastes a farmer's tap.

| Tab | Purpose |
| --- | --- |
| Today | Today's record for the active batch. The app opens here. |
| Batches | List of batches, add one, switch the active one, manage one. |
| Money | What the batch earns and costs. |
| More | Vaccinations, flock summary, export, housing, language, password, sign out. |

If the farmer has more than one open batch, a batch switcher sits at the top of
Today. It remembers the last one used.

## Screens

### Sign in and sign up

- One field for "Phone number or email", one for password.
- Sign-up adds: name, and a consent tick that must be ticked.
- Consent text (English, version `v1`): "KukuData stores the farm records you
  enter so it can show you your numbers. Your records are stored on servers
  in [COUNTRY]. Only you can see them, plus KukuData staff when you ask for
  help. You can download your records at any time and ask us to delete them."
  Save `consent_at` and `consent_version` on the farmer's row.
- `[COUNTRY]` is not known yet. Stephen must read the region off the Supabase
  project settings. Do not ship sign-up with the placeholder or a guess.
- Stay signed in. A farmer should not see this screen again on that phone
  unless they sign out.
- "Forgot password?" shows: "Call or WhatsApp us on <support number> and we
  will reset it." (There is no SMS or email reset yet. See data-model.md.)
- No operator or staff option anywhere in the farmer app.
- The old login had an illustrated dawn scene (`SCENE_SVG` in
  `legacy/streamlit/app.py`). Reuse it if it fits the new design. Optional.

### Today (the product)

Top of screen: batch name, day number, birds alive.

Then the insight sentence (rules in domain-rules.md), for example:
"This week each egg cost you KSh 11.50 in feed. You sell at KSh 15."

Then a two-way switch: **Today / Yesterday** (Today selected). Yesterday lets
a farmer who missed an evening catch up in phase 1. It uses the same form and
the same rules, and opens filled if yesterday is already saved. Any older date
waits for "Fix an earlier day" (phase 3).

Then the form. Fields in this order, large, one per row:

| Field | Shown for | Input | Notes |
| --- | --- | --- | --- |
| Eggs collected | Layers, Kienyeji | Trays + loose eggs | Stored as a count: trays × 30 + loose |
| Eggs broken or used at home | Layers, Kienyeji | Count, default 0 | Collapsed behind "Some eggs broken or eaten?" |
| Feed given | All | Kilos, with quick buttons: "Same as yesterday" (main), "+25 kg", "+50 kg" | Stored in kg. The + buttons add to what is typed. Never say "bag": farmers buy 50 and 70 kg bags. |
| Deaths | All | Stepper, default 0 | |
| I weighed some birds today | All | Tick, then grams | Weight is stored only when ticked |
| I sold birds today | All | Tick, then number sold and total KSh received | |
| Note | All | Short text, optional | |

- One "Save" button. After saving, show exactly what was saved, in words.
- If today is already saved, open the form **filled with the saved values** and
  label the button "Update today's record". Never reset a field to zero.
- Validation rules are in domain-rules.md. Show the problem beside the field in
  plain words and keep everything the farmer typed.
- Works offline (phase 2): the save goes to an outbox and the screen says
  "Saved on this phone. Will send when you have signal." Show a small count of
  records waiting. Sync without the farmer doing anything.

### Batches

- List of open batches: name, bird type, day number, birds alive, last record.
- "Add a batch": name, bird type (Layers, Broilers, Kienyeji), number of birds,
  start date, **and the prices the money number depends on**, filled in from
  the defaults for that bird type so the farmer can correct them on the spot:
  feed price per 50 kg bag (all types), egg price (Layers, Kienyeji), meat
  price per kilo (Broilers). Without this, the phase 1 insight sentence would
  rest on our guess, not the farmer's price. Start date cannot be in the future. Prices and targets are filled from the defaults for that bird
  type and can be changed later. The vaccination schedule is created with it.
- Manage a batch: rename, correct the bird count or start date, change prices,
  close it (with a closing date), reopen it, delete it.
- Delete is for mistakes only. It needs the batch name typed to confirm, and it
  removes that batch's daily records and vaccinations.
- Closed batches sit in a collapsed list. Their numbers are frozen at the
  closing date.

### Fix an earlier day

From Today or Batches: pick a date, see that day's saved values in the same
form, change them, save. Or delete that day. Editing an old day must not change
which weight counts as "latest" (defect 1).

### Money

One view per bird type, because each earns differently.

- **Layers:** estimated egg value, feed cost, feed margin, then other costs and
  housing, then profit after all costs. A simple eggs-per-day chart.
- **Broilers:** per batch: bird sales, feed cost, other costs, housing, profit
  after all costs, profit per bird sold. Feed per kilo gained (FCR) with the
  plain explanation "kilos of feed to grow one kilo of chicken".
- **Kienyeji:** both, with the share of income from eggs and from birds.

Costs entry on this screen:

- Per batch: chicks, vaccines and medicine, labour, anything else (KSh).
- Farm-wide housing: "What did the house and equipment cost?" and "How many
  years will it last?" (default 5). Stored as cost and life in months.
- Prices per batch: egg price, feed price per 50 kg bag, meat price per kilo.

Label egg income "estimated" everywhere. State the feed margin and the profit
after all costs as two separate lines. Farmers act on the first and are
surprised by the second.

### Vaccinations

- A list, not a grid: "Due this week", "Overdue", "Coming up", "Done".
- Each due item has one button: "Given today". Optional: date given, vaccine
  batch number. Other choices: "Skipped", "Does not apply".
- The notice from domain-rules.md is always visible on this screen.

### Flock summary (phase 4)

A page a farmer can show or send. It replaces the old "bank report". It must have:

1. Farmer name, phone, batch name, bird type, and the date range covered.
2. A month-by-month table: birds alive, eggs collected, feed used, feed cost,
   bird sales.
3. Days recorded out of days possible, shown plainly.
4. A mark on any day that was entered or changed more than two days after the
   day it describes (`logged_at` versus `log_date`, and `created_at`).
5. The line: "These figures were entered by the farmer and have not been
   independently checked."

It has no seal, no score and no reference to any regulation.

### Export

One button: download every record as a CSV file. Columns as in the old app plus
`eggs_lost`: batch, bird_type, date, feed_kg, feed_cost, mortality,
eggs_collected, eggs_lost, weight_sample_g, birds_sold, sale_amount, notes.

### Practice mode

A farmer with no batches sees three example batches (one of each bird type)
they can explore and log against, under a clear banner: "Practice mode. These
are example birds. Nothing here is saved." It lives in memory only. It ends the
moment the farmer creates a real batch. The old generator is
`_demo_build` in `legacy/streamlit/db.py`; its tuned parameters are worth
keeping (they produce believable lay rates, mortality and FCR).

### Admin area (phase 5)

Replaces `legacy/streamlit/operator_app.py`. Until then Stephen keeps using
the Streamlit console on his own laptop against the same database.

- Sign in with a normal account that has a row in the `operators` table.
- Alerts, most urgent first: mortality over target, overdue vaccinations,
  losing money after all costs, no records for 7 days or more.
- Farmers list: batches, birds, last record, days silent. "Never logged" and
  "stopped logging" are shown as two different things.
- Pilot numbers: farmers signed up, active in the last 7 days, gone quiet,
  never logged.
- Reset a farmer's password to a temporary one that is easy to read aloud
  (a Swahili word plus four digits, no 0 or 1). Rules in data-model.md.
- No button that writes sample data to a real account.

## Languages

English and Swahili from the first screen, switchable in More and remembered on
the farmer's row (`locale`). Numbers use thousands separators. Money is "KSh".

## Out of scope for now

Payments and subscriptions, SMS or WhatsApp reminders, phone number
verification, the symptom checker (`legacy/prototypes/kukudata-pilot-tool.html`
holds the old one), photos, multi-user farms, a marketplace, native apps.
