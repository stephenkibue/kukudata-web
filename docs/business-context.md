# Business context

Read this to understand why the product is shaped the way it is. It is a
summary of a code review and feasibility study finished on 21 November 2026.
The full report: https://claude.ai/artifact/67SVzAUa9V2QTyJfguyFps

## Where things stand

- KukuData started in July 2026. One non-technical founder. No paying users.
- As of the review there was no evidence that any farmer had used the product.
  Every statement about demand is an assumption.
- A Streamlit farmer app is live at kukudata.streamlit.app. A Streamlit
  operator console runs on the founder's laptop. Both use one Supabase project.

## Verdict of the review

- Feasible as a records tool **paid for by agrovets, feed distributors and
  cooperatives**. Not feasible as an app sold farmer by farmer.
- Farmer subscriptions alone do not break even in the model. A 300-hen layer
  farm clears roughly KSh 15,000 a month in a good month. A KSh 300 fee is the
  first thing cancelled in a bad one.
- A direct competitor (FarmTrackAI) already has offline sync and an Android
  app. KukuData will not win on features. The opening is records that someone
  else trusts: the farmer first, then an agrovet, then a lender.

## Direction chosen

| Decision | Choice |
| --- | --- |
| First segment | Layer farmers with 300 to 2,000 hens near towns |
| Farmer message | "Know what each egg costs you." |
| Agrovet message | "See which customer needs feed this week." |
| Channel | Two agrovets introduce their own customers. In-person set-up. |
| Prices to test | Farmer KSh 300 a month. Agrovet KSh 10,000 a month per branch. Cooperative KSh 100 per active member. All untested. |

## What this means for the rebuild

1. **The daily record is the product.** If farmers do not log on four or more
   days a week, nothing else matters. Speed of entry and one useful number
   beat every other feature.
2. **Trust in the numbers is the asset.** Wrong figures or overclaimed reports
   destroy the one thing the product can sell later. Hence the tested domain
   module and the plain "flock summary".
3. **Build for a second audience later.** An agrovet view (which of my
   customers is running low on feed, who has a vaccine due) is the likely first
   paid feature. Do not build it now. Do not make choices that block it:
   keep `farmer_id`, dates and feed quantities clean.
4. **Offline matters more than polish.** Chicken houses have poor signal.

## The gates

The review set stop-or-go gates. They were written before any rebuild was
planned and they still apply.

| Gate | Test |
| --- | --- |
| Retention | 8 of 15 pilot farmers logging on 4 or more days a week in week four |
| Payment | 5 farmers pay KSh 300, or 1 agrovet signs a paid trial |

A missed gate means stop building and find out why.

**The review advised against rebuilding before the retention gate.** Stephen
has chosen to rebuild now. The honest way to do both: ship phase 1 (the daily
loop) fast, put it in front of pilot farmers, and let what they do decide
phases 3 to 5. If you (Claude Code) are asked to build a phase 3 feature before
any farmer has used phase 1, say so once, then do what Stephen decides.

## Things only Stephen can do

- [ ] Create a second Supabase project for testing and run the two SQL files.
- [ ] Read the region of the live Supabase project and give it for the consent text.
- [ ] Run `migration-09-rebuild.sql` on the live project once it has passed on test.
- [ ] Create the Netlify account and enter the environment variables.
- [ ] Give the support phone number farmers should call.
- [ ] Get a vet to review the three vaccination schedules.
- [ ] Confirm who owns `kukudata.app`.
- [ ] Review the Swahili.
- [ ] Recruit two agrovets and the first pilot farmers.

## Older documents

`legacy/docs/` holds the August architecture note, brand kit, marketing plan,
revenue routes and October progress report. They are background. Where they
disagree with this folder's `docs/`, this folder wins. In particular: the
brand kit's colours and tagline are superseded, and the architecture note's
plan to keep Streamlit as the farmer app is superseded.
