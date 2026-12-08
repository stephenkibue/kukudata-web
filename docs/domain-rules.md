# Domain rules

Every number the app shows comes from the rules on this page. The executable
version is `reference/calc_reference.py`. The test data is
`reference/golden-cases.json` (12 calculation cases, 12 validation cases).
Port the reference to `src/domain/` and make every case pass before building
any screen.

How to compare against the golden cases: expected values are rounded (money
and cost figures to 2 decimal places, FCR to 3, percentages to 1 or 2). Round
your result the same way or compare within 0.05. Do the arithmetic in full
precision and round only for display and for the comparison. `null` in the
JSON means "nothing to show", never 0. An independent JavaScript port written
from this page alone matched all 348 expected values.

Where this page and the old code disagree, this page wins. The disagreements
are the defects in `acceptance-tests.md`.

## Constants

| Name | Value | Meaning |
| --- | --- | --- |
| `BAG_KG` | 50 | Feed prices are per 50 kg bag |
| `INITIAL_CHICK_WEIGHT_G` | 40 | Day-old chick weight, used in weight gain |
| `QUIET_DAYS` | 7 | Days without a record before a farmer counts as gone quiet |
| `DAYS_PER_MONTH` | 30.4375 | For spreading housing cost |
| Default housing life | 60 months | Until the farmer sets their own |
| Egg tray | 30 eggs | |
| Egg-laying bird types | Layers, Kienyeji | Egg fields and cost per egg apply |
| FCR bird types | Broilers only | See "Why FCR is broilers only" |

## Defaults copied onto a new batch

Prices are starting points from mid-2026 research. They are copied to the batch
at creation and the farmer can change them. Three of them were not re-checked
in November 2026: egg price, chick price and broiler sale price.

| Bird type | Target FCR | Target mortality % | Target weight g | Egg price KSh | Meat price KSh/kg | Feed price KSh/bag |
| --- | --- | --- | --- | --- | --- | --- |
| Broilers | 1.60 | 2.5 | 1800 | 0 | 400 | 4500 |
| Layers | 2.10 | 4.0 | 1600 | 15 | 0 | 3900 |
| Kienyeji | 2.80 | 5.0 | 1800 | 25 | 0 | 3900 |

Meat price is 0 for Layers and Kienyeji on purpose. Spent hens and kienyeji
birds sell at prices that vary too much to guess. The farmer records the money
actually received when birds are sold.

Broilers reach market weight in about 6 weeks (35 to 49 days). Not 4 months.

## Dates

- "Today" is the calendar date in Africa/Nairobi (UTC+3, no daylight saving).
- Dates are stored and compared as `YYYY-MM-DD`. Never build a date from a UTC
  timestamp without converting.
- **Day number** = (end − start date) in days + 1. The start date is day 1.
  `end` is the closing date for a closed batch, otherwise today. A closed batch
  never gets older.

## Core figures

| Figure | Rule |
| --- | --- |
| Deaths | Sum of `mortality` over the batch's records |
| Birds sold | Sum of `birds_sold` |
| Birds alive | Birds placed − deaths − birds sold, never below 0 |
| Mortality % | Deaths ÷ birds placed × 100. Measured against birds placed, so selling birds does not change it. |
| Feed used | Sum of `feed_kg` |
| Feed cost of a day | The stored `feed_cost`. If it is 0 and `feed_kg` > 0 (an old record), use `feed_kg` ÷ 50 × the batch feed price, for that record only. |
| Feed spend | Sum of the feed cost of each day |
| Saleable eggs | Eggs collected − eggs lost, never below 0 |
| Estimated egg value | Saleable eggs × the batch egg price. An estimate. Never call it revenue or sales. |
| Bird sales | Sum of `sale_amount` (money actually received) |
| Income | Estimated egg value + bird sales |
| Other costs | Chicks + vaccines + labour + other when any of those is above 0. Otherwise the old single `other_costs` figure. Never both. |
| Housing share | See below |
| Total costs | Feed spend + other costs + housing share |
| Feed margin | Income − feed spend |
| Profit after all costs | Income − total costs |
| Days recorded | Number of distinct dates with a record |
| Records kept % | Days recorded ÷ day number × 100, capped at 100 |

### Saving a day

- One record per batch per date. The database enforces it. Saving again for
  the same date replaces that record (an upsert on `flock_id, log_date`).
- `feed_cost` is written when the day is saved: `feed_kg` ÷ 50 × the batch feed
  price at that moment. A later price change must not reprice old days. When a
  day is edited and its `feed_kg` is unchanged, keep its stored `feed_cost`.
- `weight_sample_g` is NULL unless the farmer ticked that they weighed birds.
- `logged_at` is set on every save. `created_at` is set once.

### Latest weight

The `weight_sample_g` from the record with the **latest `log_date`** among
records that have a weight above 0. Never the most recently saved record.

### Feed per kilo gained (FCR), broilers only

```
weight gained (kg) = (birds alive + birds sold) × (latest weight g − 40) ÷ 1000
FCR                = feed used (kg) ÷ weight gained (kg)
feed cost per kg gained = feed spend ÷ weight gained (kg)
```

- Shown only when latest weight is above 40 g and feed used is above 0.
  Otherwise show a dash and "record feed and a weight".
- Birds already sold are counted, because the feed grew them. Dead birds are
  not counted: they ate and produced nothing, which correctly counts against
  the batch.
- One function. Every screen that shows FCR calls it. There is no second
  formula anywhere.
- Known limit: sold birds are assumed to weigh the latest sample weight.

### Why FCR is broilers only

A laying hen stops gaining weight at point of lay and still eats about 115 g a
day. Feed divided by weight gain looks catastrophic and means nothing. Laying
birds are judged on feed cost per egg.

### Feed cost per egg, laying birds

- **Headline (Today screen):** feed cost ÷ saleable eggs over the last 7
  calendar days including today. Needs records on at least 3 of those 7 days,
  otherwise show nothing. This is the number in the insight sentence.
- **Whole batch (Money screen):** feed spend ÷ saleable eggs for the batch.
  This includes months of rearing feed before the first egg, so it is far
  higher early in lay. Label it "since the batch started".

In the golden cases the same flock shows KSh 37.43 whole-batch and KSh 11.50
for the last 7 days. Showing the first as the headline would tell a profitable
farmer they are losing money.

### Housing share

Housing is a monthly cost, charged for the time a batch was in the house.

```
monthly housing cost = housing cost ÷ housing life in months
batch housing share  = monthly housing cost × (day number ÷ 30.4375) ÷ open batches
```

- `open batches` is how many of the farmer's batches are open now, at least 1.
  For a closed batch use 1.
- This is a simplification: it splits equally, not by bird numbers, and uses
  today's batch count for the whole period. Say so in the code. Do not add
  precision the farmer's inputs cannot support.

## The insight sentence

One sentence on Today. Pick the first rule that applies.

| Bird type | Condition | Sentence |
| --- | --- | --- |
| Layers, Kienyeji | 7-day cost per egg available, egg price set | "This week each egg cost you KSh {cost} in feed. You sell at KSh {price}." |
| Layers, Kienyeji | 7-day cost available, no egg price | "This week each egg cost you KSh {cost} in feed. Add your egg price to compare." |
| Layers, Kienyeji | Records on 3 or more of the last 7 days, but no saleable eggs in them (young hens not laying yet) | "No eggs yet. This week's feed cost you KSh {feed}." `{feed}` is the feed cost of those 7 days. |
| Layers, Kienyeji | Not enough records this week (fewer than 3 of the last 7 days) | "Record 3 days this week to see what each egg costs you." |
| Broilers | FCR available | "Your birds are using {fcr} kg of feed for each kg they gain. Your target is {target}." |
| Broilers | No weight yet | "Weigh a few birds to see how well your feed is working." |
| Any | Mortality % above target | Add: "{deaths} birds lost so far, above your {target}% target." |

## Validation: what blocks a save

Every code below blocks the save except `weight_looks_like_kilos`, which asks
the farmer to confirm.

Codes match `validate_entry` in the reference. `alive` is birds alive before
this entry.

| Code | Rule |
| --- | --- |
| `date_in_future` | The date is after today |
| `date_before_start` | The date is before the batch start date |
| `deaths_exceed_alive` | Deaths > alive |
| `eggs_exceed_hens` | Laying birds: eggs collected > alive × 1.05 |
| `eggs_lost_exceed_collected` | Eggs lost > eggs collected |
| `weight_ticked_but_zero` | "I weighed" ticked and weight is 0 |
| `weight_looks_like_kilos` | Weight above 0 and below 50 g. Ask: "Did you mean {w × 1000} g?" **Not a block:** the domain function still returns this code (the golden case needs it), but the screen treats it as a question. The farmer can change the number or confirm it and save, because chicks really weigh 40 to 50 g in their first days. |
| `sold_exceed_alive` | Birds sold > alive |
| `sold_without_amount` | Birds sold > 0 and no money recorded |
| `deaths_plus_sold_exceed_alive` | Deaths + birds sold > alive |

When editing an existing day, compute `alive` without that day's own deaths and
sales, or a correct record will fail against itself.

## Vaccinations

- A vaccine is **due** when its scheduled day ≤ the batch's day number and it
  is not marked "N/A".
- **Done** means marked "Given". "Skipped" is not done.
- **Overdue** means due and still "Pending".
- Vaccination % = given ÷ due × 100. With nothing due yet, show "Nothing due
  yet". Never 100%.
- Stored status values are exactly `Pending`, `Given`, `Skipped`, `N/A`.

### Schedules (UNREVIEWED: no vet has approved these)

Created as rows in `vaccination_records` when a batch is created.

| Day | Broilers | Method |
| --- | --- | --- |
| 0 | Marek's Disease | Hatchery (s/c) |
| 7 | Newcastle (NCD) + IB | Eye / nasal drop |
| 14 | Gumboro (IBD) | Drinking water |
| 18 | Gumboro (IBD) Booster | Drinking water |
| 21 | Newcastle (Lasota) Booster | Drinking water |

| Day | Layers | Method |
| --- | --- | --- |
| 0 | Marek's Disease | Hatchery (s/c) |
| 7 | Newcastle (NCD) + IB | Eye / nasal drop |
| 14 | Gumboro (IBD) | Drinking water |
| 21 | Gumboro Booster | Drinking water |
| 28 | Fowl Pox | Wing web |
| 42 | Fowl Typhoid | Injection |
| 56 | Newcastle (Lasota) | Drinking water |
| 112 | Fowl Typhoid Booster | Injection |

| Day | Kienyeji | Method |
| --- | --- | --- |
| 0 | Marek's Disease | Hatchery (s/c) |
| 7 | Newcastle (NCD) + IB | Eye / nasal drop |
| 14 | Gumboro (IBD) | Drinking water |
| 21 | Gumboro Booster | Drinking water |
| 28 | Fowl Pox | Wing web |
| 45 | Fowl Typhoid | Injection |
| 56 | Newcastle (Lasota) | Drinking water |

Known gap: the layer schedule has no Newcastle dose after day 56. A major
Kenyan hatchery's programme gives one at weeks 16 to 18, and its vet advises
boosters every three months during lay. Do not "fix" this by inventing doses.
Stephen is getting a vet to review all three schedules. Keep the schedules in
one data file so the reviewed version is a one-file change, and existing
batches can be given the new rows.

**Notice to show wherever a schedule appears:**
"This is a general guide. It has not been reviewed by a vet for your farm.
Vaccines and timing differ by hatchery and area. Confirm with your vet or
agrovet before you vaccinate."

## Admin alerts (phase 5)

| Alert | Rule | Urgency |
| --- | --- | --- |
| Mortality | Mortality % above the batch target | 1 if at least twice the target, otherwise 2 |
| Vaccination | At least one overdue | 1 if more than two overdue, otherwise 2 |
| Losing money | Income above 0 and profit after all costs below 0 | 2 |
| No records | Last record 7 or more days ago | 1 if 14 or more days, otherwise 3 |
| No records | Batch older than 3 days with no record at all | 3 |

Sort by urgency, then by kind. A farmer with no record ever is "never logged",
which is an onboarding problem. A farmer whose last record is old has "gone
quiet", which is a retention problem. Keep them separate in every count.
