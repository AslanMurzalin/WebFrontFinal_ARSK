# CusDev synthesis

Status: **interim. Interviews 9–15 are not run yet. Based on 8 counted interviews (R01-R08; target 15)** plus **8 gamer screening/follow-up chats (S01-S08; ages 18–21)** that are not yet counted toward the 15 because they contain interviewer summaries rather than verbatim quotes and lack confirmed test dates/contacts (see `cusdev-log.md`). Counts below match the log exactly. Update after any further answers.

## Top 3 observed pains (R01-R08, counted)

| # | Pain | Respondents (of 8) | Evidence |
|---|------|--------------------|----------|
| 1 | **Context and decisions get lost when topics mix in one chat; messages go unnoticed** | 5 (R01, R02, R04, R06, R07) | R02: «сообщения по одной задаче уходят вверх, а спустя время приходится искать, где именно договорились»; R06: «теряются важные детали … приходится повторять несколько раз» |
| 2 | **Chat, tasks and documents are not linked, so agreements are moved by hand** | 3 (R02, R06, R07) | R02: no Telegram-GitLab link; R06: «Всю работу приходится делать вручную» |
| 3 | **Finding an old agreement or catching up costs time** | 3 (R01, R02, R03) | R01: ~1 h per group report; R03: ~2 h per week |

Cost evidence in R01-R08 is small and self-reported: 1-2 hours per week, some rework, one lost-revenue case (R06, no figure), two cases of lost marks (R05, R07). **No respondent in R01-R08 reported paying money for a communication tool** (not asked), and **no commitment was recorded** (the commitment ask was not part of the interviews).

## What this says about the gamer wedge (R08 + S01-S08)

- **The gamer wedge is partially explored but still not formally validated.** Only 1 of the 8 counted respondents is a gamer (R08), and he reports no pain: his group uses Telegram/WhatsApp for text and Discord for voice and says things are «досконально обговаривается».
- **However, the 8 gamer screening/follow-up chats (S01-S08, ages 18–21) show concrete voice, joining, and call-stability friction:**
  - **Apps used while playing:** Discord 4 (S01, S03, S04, S06), WhatsApp 4 (S02, S06, S07, S08), Telegram 1 (S07), in-game CS2 chat/voice 1 (S05). *(S06 and S07 use two apps.)*
  - **Breakdowns reported (7 of 8):** mic/voice cut out (S06, ~5 min), friend couldn't join Discord server (S01, ~10 min), teammate's mic stopped working (S04, 5–10 min), WhatsApp call dropped / interrupted by incoming calls (S02, 3–5 min), poor internet lowered WhatsApp call quality (S08, 5–10 min), awkward switching between Telegram and WhatsApp (S07, a few min), hard to coordinate with random CS2 players (S05). Only S03 reported no breakdown.
  - **Willingness to pay:** **1 of 8** reported paying — **$9.99 for Discord Nitro** (S03); 7 reported paying $0.
- The thesis in `office-hours.md` (lightweight, always available, reliable voice, works on weak networks) now has **directional signal from S01-S08** (especially S01, S04, S06, S08), though RAM usage and device specs were not tested.
- Reported gamer groups are small (**1–4 people** plus random players in S01-S08; ~10 in R08), smaller than the 10-100-member communities assumed in `office-hours.md`.

## Invalidated or unconfirmed assumptions

- **«Mixed topics in one chat are painful for everyone» is not universal** (R05 and R08 explicitly say it is fine).
- **Gamer pain around voice/connection reliability: supported by screening notes (S01, S02, S04, S06, S08), awaiting verbatim quotes to count formally.**
- **Willingness to pay: low so far, but non-zero** — 1 gamer (S03) pays **$9.99/mo for Discord Nitro** (and explicitly said he does not need the prototype); the other 7 gamers pay $0. Not asked in R01-R08.
- **Demand (early prototype interest in S01-S08):**
  - **Yes, wants it:** 3 (S01, S04, S06)
  - **Willing to try once:** 4 (S02, S05, S07, S08)
  - **No, doesn't need it:** 1 (S03)
  - *Note:* none of the 3 "yes" responses have a confirmed date/contact logged yet.

## Spec changes

Only changes the team actually makes belong here. **Proposed, to be confirmed and then reflected in the PRD:**
1. Give search and channel organisation higher priority, because R01-R08 pains 1 and 3 point to it.
2. Keep the Telegram bridge in scope (used by R02, R05, R08, and S07; tried by S06 and S08).
3. Prioritise **fast, frictionless joining and reliable mic/voice setup** (simple UI without confusing invite flows), addressing the 3–10 min lost by S01, S04, S06, and S07.
4. Re-check the target segment: either describe the ICP honestly as small teams/friend groups (2–10 people), or run more interviews with larger gaming communities (10–100 people).

## Kill / pivot check (from `office-hours.md`)

The criterion was: pivot if fewer than 3 of 15 respondents agree to test the V1 link with their group.
- **In R01-R08 (counted):** **0 agreements recorded**.
- **In S01-S08 (screening):** **3 respondents explicitly said they want it and agreed to review/test** (S01 — ready to show friends, S04 — agreed to test mic setup, S06 — agreed to 10-min review), and **4 more said they are willing to try it once** (S02, S05, S07, S08).
- **Status:** still pending formal verification. Next step: convert S01, S04, and S06 (and any willing S02/S05/S07/S08) into **dated commitments with contacts and verbatim quotes** so they can count toward the 15.

## Limitations

- 8 of 15 target interviews formally counted (R01-R08); only one gamer in that set; most are university students.
- Source and date/method were not recorded for R01-R08.
- Several answers in R01-R08 are short, and some respondents answered a different question than the one asked (e.g. R04, Q3).
- Segments are mixed (student project teams, one dev team, one business), so the R01-R08 pain counts are **not** specific to gamers.
- The 8 gamer chats (S01-S08; ages 18–21) are summaries rather than verbatim quotes, and exact group size was not recorded for S08.
