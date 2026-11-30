---
name: ppc-story
description: Load when writing the audit - how to turn claims into a story a busy brand manager reads in five minutes and believes - front-loaded takeaways, one takeaway per chapter, plain English with the number beside the claim, leave-alone and not-covered sections, and the report contract.
---

# Writing the audit

The reader is a busy brand manager. He has his dashboards. After five minutes
he should think: *I could not have got this any other way.* That happens when
the audit tells him something true about his business he did not know, proves
it, and tells him exactly what to do about it.

## Shape

1. **The answer first.** Three things worth the most money a month, the one
   thing to leave alone, and the scale answer in one line ("about $25k more a
   month fits at today's ACoS; here is where").
   If the owner told you what worries them most, answer it here too, in
   `answer.worry`: what the data says about that one thing, in a sentence or
   two, even when the answer is "that part is fine", with the claims that show
   it from the account's data. If the connected data cannot tell, say so
   plainly with `"answered": false` and no claims. It sits under the top
   three; it never replaces them.
2. **Your business, as the data shows it.** The portrait, and what good looks
   like for *this* business: the ACoS / TACoS band it can afford by job, beside
   today. This is often the most valuable page.
3. **How the account is run** (`ppc-playbook`): the strategy its tactics add
   up to, beside what the owner wants, then what is working, not working,
   missing and out of place, the most money first. The platform lays this
   section out from `playbook`; your words are each tactic's `why`.
4. **Chapters**, each one claim-led and in money order. Each chapter has one
   takeaway sentence a manager could repeat to his boss, and the claims that
   prove it.
5. **The plan per tier**: moves, rollout, check-ins, stop rules.
6. **Leave alone**: what is working, what was checked, why not to touch it.
7. **Not covered** and **assumptions**: what the data could not answer and what
   would; what was assumed and what the owner told us.

## Sentences

- The thing that happens in his account, in his words: "two campaigns that beat
  your ACoS switch off every afternoon" — never a category name like "budget
  optimisation".
- The number beside every claim, with its count and window: "41 search terms,
  1,280 clicks, no orders in 60 days at your 11% conversion rate — chance of
  that by luck is under 1 in 1,000".
- Confidence in words: "very likely", "likely", "worth testing".
- Look forward. Not who set it up badly or how long it has run.
- Small is small. Never dress up a $40 saving.
- Never state a trend or number the data does not show.
- Insight beats volume. Five claims that change what he does beat thirty that
  restate his dashboard.

## What makes it worth $60k

- It knew what his business is and derived what good looks like for it.
- It found money he could not see (share gaps, under-invested acquisition,
  spend defending sales he already owns, a stockout coming).
- It proved each claim and said how sure it is.
- It told him what *not* to do.
- It gave a plan he can execute on Monday, with a way to know in two weeks if
  it works.

The report contract (the JSON the platform accepts) is in your brief. The
platform renders the readable report, workbook and change sheet from it; the
words on them are yours.

## The one page and the presentation (`story`)

The platform also renders `ppc-story.html` (one page, read in a minute) and
`ppc-presentation.html` (one idea a slide; it prints one slide a page, so the
owner can save it as a PDF) from the report's `story`. Write it last, from the
claims you already proved. Write it as the owner of an agency talks to a busy
brand manager: say more with fewer words, and let a chart carry what a
sentence cannot.

- **Grade 10 or under.** The gate measures it and refuses more. Short
  sentences (20 words at most), short common words. "The extra money did not
  pay", not "marginal returns deteriorated".
- **No new facts.** Every part that shows a number names the claims it comes
  from (`claims`), and says nothing they do not. The reviewer checks it (R10).
- **Round for the eye.** "$61k", "27%", "+50%": the proof keeps the exact
  figure.

| Part | What it holds | Limits |
|---|---|---|
| `headline` | The answer in one line. `accent`: the word or two to colour | 9 words, 60 chars |
| `lede` | The two sentences under it | 160 chars |
| `numbers` | 2-4 key numbers: `label`, `now`, `was`, `change`, `better` (true, false or null), `claims` | label 18, now 10 |
| `points` | 1-4 things that happened: `title`, `sub`, a `chart` (and `chart2`), `big` + `big_text`, `note`, `claims` | title 60, sub 160 |
| `leaks` | Up to 3 fixes worth money: `name`, `big`, `unit`, `text`, `cost`, `icon`, `chart`, `claims` | text 130 |
| `worry` | The answer to what worries the owner (`answer.worry`): `answer`, `why`, `chart`, `claims` | answer 40 |
| `keep` | Up to 4 things to leave alone: `big`, `text`, `icon`, `claims` | text 70 |
| `plan` | Exactly 3 steps: `when`, `title`, `text`, up to 3 `items` | title 24 |
| `callouts` | Up to 2 boxed numbers: `big`, `text`, `tone` (good or warn), `claims` | text 110 |
| `asks` | Up to 3 questions for the owner: `question`, `why` | question 70 |

A chart is `{"kind", "title", "rows": [{"label", "value", "shown", "note",
"tone"}]}`. `bars` compares 2-5 values on one scale. `split` shows the parts of
one whole (2-3). `scale` places 1-4 percents against a `line` (`{label,
value}`, the break-even): the zone under it pays, the zone over it does not.
`value` sets the length; `shown` is what is printed ("+20%", "$78k"). `tone`
is `bad`, `good`, `base`, `muted` or `dark`; red is for money lost, green for
money made. Icons: lamp, swap, target, cut, flask, flag, box, down, up, coin,
shield, tag, star, alert, clock, doc, check, question.
