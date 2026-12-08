# KukuData — the three revenue routes, examined

*Research conducted August 2026. All three assume the pilot has produced
evidence first; none of them work as a cold pitch with zero users.*

---

## Route 1 — Agrovets and feed suppliers

### The idea

The agrovet gives KukuData to their poultry customers, free to the farmer. In
return they get something they badly want: a reason to contact a customer
before the customer thinks to visit a competitor.

### Why this is more plausible than it sounds

This model already exists in Kenyan agriculture and is being run by companies
much larger than you. Yara operates **YaraConnect**, described as
<cite index="16-1">a retailer-facing application that establishes retailer loyalty in the smallholder farmer ecosystem by creating value-added services and enabling them to serve farmers better</cite>.
Platforms like Digifarm and iProcure have gone further, <cite index="14-1">digitalising the supply chain to lock out counterfeits</cite> —
a serious problem in the input trade.

So the model is validated. The question is whether a poultry-specific version
has room, and it plausibly does: the big platforms are built around crop inputs
(seed, fertiliser, crop chemicals), not flock management.

### What the agrovet actually buys

Not software. Three commercial outcomes:

1. **Repeat purchase timing.** KukuData knows a farmer's feed consumption rate.
   That means it knows roughly when they'll run out. An agrovet who can text
   "you're about three days from finishing your bag" converts a browse into a
   sale.
2. **Vaccination calendar as a sales calendar.** The app already knows every
   flock's schedule. A vaccine due on day 21 is a purchase due on day 20. This
   is arguably the strongest hook — it's a scheduled, predictable, repeating
   sale that the agrovet would otherwise miss.
3. **Retention.** A farmer whose records live in a system the agrovet gave them
   has a small but real reason to keep going back.

### What to build (only after they say yes)

An agrovet dashboard: their customers' flocks, who's low on feed, whose
vaccinations fall due this week. That's a modest extension of the operator
console you already have — the alerts page is nearly this already.

### The honest risks

- **You'd be building for the agrovet, not the farmer.** The farmer becomes the
  product being marketed to. Worth being clear-eyed about that, and about the
  fact that farmers may notice and mind.
- **Data ethics.** Telling an agrovet what a farmer's flock is doing requires
  the farmer's genuine consent — not buried in terms, but explained. Get this
  wrong and you lose the trust the whole thing depends on.
- **Small agrovets can't pay much.** The ones who can are chains, and chains
  move slowly.

### How to test it cheaply

Ask one agrovet a single question: *"If I could tell you which of your poultry
customers will need feed this week, what would that be worth to you?"* Their
answer — including a vague one — tells you most of what you need.

---

## Route 2 — Cooperatives and SACCOs

### The scale involved

This is a much bigger sector than most people assume. Kenya has
<cite index="22-1">over 14,000 registered cooperatives, with SACCOs alone managing over KES 1.2 trillion in assets and serving more than 6 million members</cite>.
By 2026 the regulated sector had <cite index="20-1">surpassed the trillion-shilling mark, driven by aggressive digital adoption</cite>.

### Why the timing is unusually good

The sector is actively spending on digital tools right now.
<cite index="18-1">More SACCOs are investing in mobile banking platforms, integrated core banking systems, and automated loan processing tools, while data-driven decision-making is becoming a core capability</cite>.
And member expectations have shifted: <cite index="19-1">98.9% of SACCO members now prefer digital channels like mobile apps and agency banking over visiting physical branches</cite>.

There's also a direct precedent in livestock. Dairy cooperatives digitised
first, and it worked — at Mau Dairy, <cite index="17-1">each farmer has a supply number updated on every delivery, and receives a text detailing the amount delivered that month and the cumulative payment accrued</cite>.
Poultry cooperatives have no equivalent.

### What a cooperative actually buys

- **Member value they can point to at the AGM.** Cooperatives compete for
  members and need visible benefits.
- **Aggregate visibility.** A poultry cooperative currently has no idea what its
  members' flocks are doing. KukuData's operator console gives them exactly
  that, and it's already built.
- **Better lending decisions.** If the cooperative lends to members — most do —
  flock records are underwriting data. This is where routes 2 and 3 join up.

### Why this is probably your best commercial route

One conversation reaches hundreds of farmers. The cooperative already collects
fees, so there's an existing payment mechanism and no need to persuade
individual smallholders to part with money they don't have.

### The honest risks

- **Slow.** Cooperative decisions go through committees and AGMs. Expect months.
- **Procurement expectations.** A trillion-shilling sector under
  <cite index="18-1">stricter governance, reporting, and risk management requirements from the SACCO Societies Regulatory Authority</cite>
  will ask about data protection, uptime and support. You'd need real answers.
- **You may be asked to integrate** with their existing systems, which is
  significant work.

### Where to start

The Cooperative Alliance of Kenya is the national apex body and a sensible
starting point for finding poultry-focused cooperatives. But the faster route is
your county's cooperative officer, who knows the local ones by name.

---

## Route 3 — The bank report

### Why this is the most underrated

One industry piece describes the problem so precisely it's worth quoting at
length:

> <cite index="32-1">Walk into any credit department and ask what they know about a given smallholder farmer. Usually, nothing. No record of what she grows. No history of what she sells. No proof of income. She may have farmed profitably for twenty years. To the lender, she does not exist. Banks lend to what they can see. A salaried worker has payslips. A shopkeeper has till records and M-Pesa statements. A farmer has no farm records, just memory and a notebook, if that.</cite>

Your app produces exactly the thing that's missing. Not as a side feature — the
bank report page already exists and outputs cycle day, mortality, feed
conversion, costs, revenue and net profit, timestamped.

### The size of the gap

<cite index="24-1">Less than 1 percent of bank lending goes to agriculture, against an estimated $450 billion global agricultural lending gap</cite>.
In Kenya specifically, <cite index="24-1">less than 10 percent of smallholder farmers have their economic needs met by traditional lenders</cite>.

### The precedent — and the competition

**FarmDrive** did this for dairy and crops: <cite index="27-1">a digital bookkeeping platform enabling farmers to track productivity, expenses and revenues, analysed to reveal performance patterns that financiers use for lending decisions</cite>.
By the end of 2020 it had <cite index="31-1">unlocked over USD 10 million in loans for more than 100,000 Kenyan smallholders, and built a digital transaction registry of more than 1.2 million farmers</cite>.

**Apollo Agriculture** does something similar with AI credit scoring, operating
in Kenya and Zambia.

Read this two ways. It proves the model works and that lenders will accept
alternative records. It also means you're not first, and would need a reason to
exist alongside them — which is poultry depth. FarmDrive started with dairy and
crops; neither models a flock cycle, FCR, or a vaccination calendar.

### Three ways to make money from it

1. **Referral fees from lenders.** A bank pays for a qualified, documented
   borrower. This is roughly FarmDrive's model — <cite index="31-1">acting as intermediary between partner financial institutions and farmers applying for credit</cite>.
2. **Farmers pay for the report itself.** A one-off fee when they need it. Easier
   to sell than a subscription, because the value is immediate and obvious.
3. **Lenders pay for portfolio monitoring.** A bank with fifty poultry loans out
   would like to know which borrowers' flocks are in trouble before repayment
   stops.

### The most compelling version

Not "we help farmers keep records." Rather: **the loan officer's economics
change.** The same source explains why banks avoid smallholders at all:

> <cite index="32-1">Because nothing is on file, every loan needs a field visit, paperwork, checks and follow-up. That effort costs roughly the same for thirty thousand shillings as for three million. On a small rural loan, the cost eats the entire margin. Banks are not being cruel when they avoid smallholders. The arithmetic simply fails at the level of one farmer.</cite>

If a KukuData report removes even one field visit, you've changed that
arithmetic. That's a much stronger pitch than farmer sympathy.

### The honest risks

- **Lenders move slowly and will want validation** — they'll ask how they know
  the data isn't invented. A farmer typing their own figures is self-reported,
  which is exactly the weakness lenders worry about. Worth thinking about now:
  vaccination batch numbers, timestamps, and consistency checks are partial
  answers; agrovet purchase records would be a stronger one.
- **Established competition** with existing bank relationships.
- **The report needs one real success first.** One farmer who got a loan is
  worth more than any pitch deck.

---

## Which to pursue, and in what order

| Route | Time to revenue | Deal size | Difficulty | Depends on |
|---|---|---|---|---|
| Agrovet | Fastest | Small | Low | A few local relationships |
| Cooperative | Slow | Large | Medium | Proof and patience |
| Credit | Slowest | Largest | High | Verifiable data |

**A sensible sequence:**

1. **Now:** pilot farmers. Nothing else works without them.
2. **Month 2:** talk to agrovets. Not to sell — to test whether the feed-timing
   and vaccination-calendar hooks land. Cheap to ask, fast to learn.
3. **Month 3–4:** approach one cooperative, once you can show retention numbers.
4. **Month 4+:** pursue credit only after a farmer has actually used a KukuData
   report for a real loan application. That single story is the entire pitch.

### One caution across all three

Every route here requires a farmer's data to leave the farmer. Get consent
genuinely and explicitly — the app already lets a farmer export and keep their
own records, which is a good position to argue from. Trust is the asset
underneath all three routes, and it's the one that doesn't come back.
