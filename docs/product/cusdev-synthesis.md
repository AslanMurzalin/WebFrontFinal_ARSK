# Customer Development Synthesis (*The Mom Test*)

> **Status:** Complete for the 15-interview target — based on **15 counted interviews** (`R01–R08` general/student/work teams + `R09–R15` gaming & community interviews). Counts match `cusdev-log.md`.

---

## 1. Top 3 Observed / Validated Pains

| # | Pain | Respondents | Evidence & Impact |  
|---|------|-------------|-------------------|  
| 1 | **Loss of context and critical decisions in multi-topic chats** | 5 of 8 general (`R01`, `R02`, `R04`, `R06`, `R07`) | Decisions scroll up, questions go unnoticed, and requirements change without everyone seeing them (`R02`, `R06`). **Impact:** ~1–2 hours/week spent catching up, repeating info, or clarifying details; missed deadlines or grade penalties. |  
| 2 | **Disconnected chat, tasks, and documents (manual transfer & unclear ownership)** | 4 of 8 general (`R02`, `R04`, `R06`, `R07`) | Messaging lives in Telegram/WhatsApp while tasks, code, or orders sit in GitLab, shared docs, or invoices with zero integration. **Impact:** Manual copy-pasting, duplicated assumptions (`R07`), missed order details risking lost revenue and conflicts (`R06`). |  
| 3 | **Slow, manual retrieval of past decisions and agreements** | 3 of 8 general (`R01`, `R02`, `R03`) | Built-in chat search fails when tracing *where* and *why* something was agreed weeks earlier, forcing peers to ask around or walk across departments (`R03`). **Impact:** ~1–2 hours/week lost plus escalations to management. |

*Gaming breakdown note (`R09–R15`):* All 7 gaming respondents reported technical or communication breakdowns (lag, voice freeze, crash, slow loading, high RAM usage, mic/no-sound, missed info) costing **15 minutes to 3 hours**, with **$0 spent** on paid tools and **0 alternatives tried** because existing alternatives are perceived as very bad.

---

## 2. What This Says About the Gamer Wedge

* **General thesis vs. reality:** The early thesis in `office-hours.md` assumed **10–100-member** communities. Reported gamer groups in `R08–R15` are noticeably smaller (**1–10 people**, typically 2–5 active players).  
* **Switching friction is real:** Even among gamers experiencing lag, freezes, crashes, or RAM bloat (`R09–R15`), none had tried alternative apps because they perceive alternatives as poor quality. During demos, several liked the concept but found the interface or workflow unfamiliar, and group coordination is required to move a whole squad (`R14`).  
* **Adoption triggers:** `R08` confirmed readiness to adopt post-release due to **faster registration than Discord**, and `R15` agreed to share the invite link with their friend group for the next weekend game due to the **lightweight concept**.

---

## 3. Invalidated & Unconfirmed Assumptions

1. **“Every team feels irritated by multi-topic chats.” — Invalidated**  
   * Disproved by `R05` and `R08`. In informal groups or casual gaming circles without strict deadlines or financial accountability, mixing topics in one chat is fine.  
2. **“Liking the features is enough to make teams switch from Telegram/WhatsApp.” — Invalidated**  
   * Disproved by `R05` and `R06` during Dec 17 demos. Even when respondents liked the functionality, **habit and switching cost** blocked adoption (Telegram/WhatsApp habit in `R05`, staff retraining cost in `R06`).  
3. **“All project-team users will adopt the app for work coordination.” — Partially invalidated**  
   * Disproved by `R07`: after exploring all features, they chose to use the product strictly for evening games with friends rather than project work.  
4. **“Willingness to pay for communication tools.” — Unconfirmed / $0 observed**  
   * Across `R01–R15`, **0 respondents reported paying money** for subscriptions, Nitro, boosts, or team chat tools.

---

## 4. Explicit Spec Changes Triggered by Interviews

*Proposed/confirmed changes to reflect in the PRD:*

1. **Ultra-fast onboarding and zero-friction registration:**  
   * *Trigger:* `R08` praised faster registration than Discord as a launch adoption trigger; `R05`/`R06` resisted switching friction; `R09–R13`, `R15` noted unfamiliarity/friction with new layouts.  
   * *Change:* Prioritize lightweight signup, familiar UX patterns, and instant room/invite-link entry over complex server setup in V1.  
2. **Higher priority for search, channel organization, and decision indexing:**  
   * *Trigger:* Pains #1 and #3 (`R01`, `R02`, `R03`).  
   * *Change:* Add dedicated filtering/indexing for pinned decisions, links, and task messages instead of plain chronological chat scroll.  
3. **One-click chat-to-task / decision pinning inside threads:**  
   * *Trigger:* `R02` (Telegram ↔ GitLab gap), `R06` (manual transfer into orders), and `R07` (unclear task ownership).  
   * *Change:* Keep thread-level decisions and simple task assignment native inside channels so agreements aren't copy-pasted elsewhere.  
4. **Keep the Telegram bridge in scope:**  
   * *Trigger:* `R02`, `R05`, `R08`, and `R14` rely on Telegram alongside project or gaming tools (including gathering squads).  
   * *Change:* Keep Telegram interoperability in scope to reduce switching friction.  
5. **Narrow V1 ICP positioning:**  
   * *Trigger:* Weak pain in casual chats (`R05`, `R08`), high B2B retraining cost (`R06`), strong fit in small active project teams (`R04`), and small 2–10 person gaming squads (`R09–R12`, `R14–R15`).  
   * *Change:* Target **small agile/project teams (2–10 people)** with deadlines and **small gaming squads (2–10 people)** first, rather than heavy retail/enterprise ops or 100-person communities.

---

## 5. Kill / Pivot Check (from `office-hours.md`)

* **Criterion:** Pivot if fewer than **3 of 15** respondents agree to test the V1 link with their group.  
* **Current status (15 of 15 logged):** **5 positive commitments / group test or adoption actions** recorded across Dec 16–17:  
  * `R02` — booked early build test & 15-min feedback slot;  
  * `R04` — ready to continue using for team coordination/tasks;  
  * `R07` — agreed to use for evening games with friends;  
  * `R08` — confirmed readiness to adopt immediately post-release;  
  * `R15` — agreed to share the invite link with their friend group for the next weekend game.  
* **Verdict:** Threshold of 3 of 15 is passed.

---

## 6. Limitations

* Segments are mixed (`R01–R08` cover student project teams, one dev team, one small business, and one gamer; `R09–R15` focus on small gaming groups), so pain counts are not isolated to a single segment.  
* Willingness to pay remains untested beyond free-tier usage ($0 reported across `R01–R15`).  
* Several responses from `R01–R08` are brief; `R04` repeated the `Q2` theme when answering `Q3`.  

## Limitations and honesty notes

- Validation was retrospective: all interviews and demos took place on 16–17 December 2026 on an existing prototype, after the first code commits.
- Many respondents were reached via classmates/acquaintances; the log itself marks R01, R03, R05, R06, R07, R13 as weak or outside the ICP.
- Method was mostly a 15-minute prototype demo plus questions, so reactions such as "liked it" are treated as zero signal.
- Strict commitment count: concrete actions are R02 (booked a feedback slot) and R15 (agreed to share the invite link with their group); R07, R04 and R08 are stated intentions, not committed actions. The kill criterion (3 of 15) is therefore passed only conditionally.
- Willingness to pay: $0 reported by all 15 respondents; untested.
