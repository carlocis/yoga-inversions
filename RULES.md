# Business rules

Every rule that decides **what appears on the page and how**, in plain language.
Each section says *why* the rule exists and *where* it lives, so you can change it.
Keep this file up to date whenever a rule changes.

---

## 1. Which dates

- All dates and times are **Paris time**, even when the program runs on GitHub's
  computers (which use UTC).
- **When you run it yourself** (`python main.py`): **Monday to Sunday of the current
  week**, including days already past.
  - Days already past are **empty for Mindbody studios** (Sputnik, Gerard Arnaud Yoga,
    Bandha): their widgets only show classes from today on. bsport studios still show them.
  - `python main.py --week next`: Monday to Sunday of the coming week.
- **The weekly online run** (`python main.py --week next`, every **Sunday at 23:07 Paris
  time** in winter): **Monday to Sunday of the coming week**.
  - If it runs on a Monday (GitHub started late, or summer time, when the run happens at
    00:07 Paris time) it shows **that same** Monday–Sunday.
  - Mindbody's new-style widgets always show **today + 7 days** and can't be asked for
    other dates, so on Sunday evening they just cover up to next Sunday.
- **The daily online run** (every day at **06:17 Paris time** in winter, 07:17 in summer,
  because GitHub's schedule is in UTC): **the current Monday–Sunday**, like a manual run.
  It's early on purpose: GitHub often starts scheduled runs late (by hours on busy days),
  so the page is usually ready by 07:00. So the
  page is refreshed each morning; on Sunday evening the weekly run switches it to the
  coming week, and Monday morning's run rebuilds that same week with fresh data.
- **A manual online run** (GitHub → Actions → Update page → Run workflow) shows the
  **current** Monday–Sunday by default, or the coming week if you pick "next".
- *Where:* `main.py` (`date_range`), `.github/workflows/update-page.yml` (schedules).

## 2. Which studios and locations

- Studios are listed in `config/studios.yaml`, each with a `platform`: `bsport`, `mindbody` or `eversports`.
- **bsport:** one company can have several locations (rooms, online classes, outdoor,
  events). Only classes at the `establishment_id`(s) listed for the studio are kept.
  It can be one number or a list (e.g. several rooms at the same address).
  No `establishment_id` = keep all locations.
- If a class was **moved** to another room/location (`establishment_override`), its new
  location is the one that counts.
- **Mindbody:** one widget per studio (`widget_id`). Optional `location:` keeps only
  classes at that location, for widgets that mix several studios.
  `widget_kind: healcode` = the older kind of widget.
- **Eversports:** one schedule widget per studio (`widget_id`), e.g. Naya Studio.
- Studios split into two entries on purpose (different addresses, same company):
  Yoga Village (Capucines / Batignolles), Baba Yoga Club (Chabrol / Grand Cerf).
  Their classes and teachers are downloaded **once per run** and shared by both entries.
- Centre Sivananda: its four rooms at the same address are one studio.
- Deliberately left out: online classes; Baba's café, massage, event venues and Reformer
  room; Yoga Village's outdoor Montmartre garden; La Canopée Trudaine (no classes);
  Sivananda's online classes, kitchen and Passerelle Debilly; Bandha's Reformer schedule and workshops widget (the workshops also appear in the
  regular schedule).
- *Where:* `config/studios.yaml`, `app/bsport.py`, `app/mindbody.py`.

## 3. Which classes are dropped before matching

| Rule | Why | Platform |
|---|---|---|
| `available: false` → dropped | The studio withdrew or hid the class; it doesn't appear on the official schedule (confirmed on Chez Simone, Baba, Yoga Village). A **full** class is still `available: true`. | bsport |
| `cancelled: true` → dropped | Cancelled class. | Mindbody (new widget) |
| `isCancelled: true` → dropped | Cancelled class. | Eversports |
| Outside the 7-day window → dropped | | all |

Known limitation: the older Mindbody widget (Bandha) can't show which classes are
cancelled — every class carries a hidden "Annulé" label — so a cancelled Bandha class
would still appear.

## 4. Which classes appear (keyword matching)

All words are in `config/keywords.yaml`. Matching:
- ignores **capitals and accents** ("EQUILIBRES" = "équilibres");
- matches **whole words only** ("ATR" matches "ATR débutants", not "théâtre";
  "pincha" does **not** match "pinchamayurasana", so long names are listed in full);
- treats **spaces and hyphens the same** in phrases ("week end" = "week-end",
  "avant bras" = "avant-bras").

A class appears if it matches **any** of these groups. If it matches several, the
first one wins (only used internally; there are no labels on the page):

### 4.1 Inversions
- **Class name** contains one of `class_name`: inversion(s), handstand, pincha,
  pinchamayurasana, forearm stand, headstand, arm balance(s), poirier, ATR,
  sur les mains, équilibres sur les mains, équilibre sur les avant bras,
  sirsasana, posture(s) sur la tête.
- **or the description** contains one of `description`: handstand, pincha,
  pinchamayurasana, poirier, forearm stand, équilibres sur les mains.
- The description list is shorter and stricter on purpose: **"équilibre" alone is
  never used**, because it usually means "balance" (known false positive: Kind Yoga's
  "Vinyasa & Yin" says "on équilibre"). "inversion", "ATR", "sirsasana" and "posture sur la tête" are name-only
  (every regular Sivananda class includes the headstand, so a description match would
  bring them all in; you want the Sivananda headstand ateliers).

### 4.2 Backbends
- **Class name only** contains one of `backbends_class_name`: backbend(s),
  back bend(s), extensions arrière, urdhva dhanurasana, dhanurasana, pont, arc.
- **Generic word, only in a workshop** (`backbends_workshop_class_name`): extension(s)
  counts **only if** the name also has a workshop word (see 4.3), e.g. ✅ Sivananda's
  "Atelier Extensions – Ouvrir le corps et le cœur", ❌ "Extensions & twists".
- **Never the description:** many Vinyasa classes mention backbends in passing
  (e.g. Rasa's "VINYASA LUNCHTIME SPIRITUAL WARRIOR"), and you want specific ateliers
  (e.g. Bandha's "ATELIER : Backbends").

### 4.3 Flexibility useful for inversions
- **Class name only.**
- **Postures, always count** (`flexibility_class_name`): hanumanasana / hanumansana,
  grand écart, splits, padmasana, lotus.
  Note: "splits" brings in Sputnik's regular weekly "Flexibility: Splits".
- **Generic words count only in a workshop** (`flexibility_workshop_class_name`):
  souplesse, flexibility, flexibilité — **only if** the name also has a workshop word
  (`workshop_words`): atelier, workshop, intensif, intensive, weekend / week-end,
  stage, masterclass, immersion, retraite, retreat.
  - ✅ "WEEKEND INTENSIF SOUPLESSE"
  - ❌ "Vinyasa Souplesse", "SOUPLESSE FLOW", "Souplesse des jambes" (regular classes)
  - ❌ "Formation Souplesse … certifiée" (teacher training: "formation" is not a
    workshop word)

### Checks done
- Tests in `tests/test_filters.py` use real class names, including ones that must
  **not** match.
- Upcoming workshops confirmed to match: Mama Yoga Sentier "ARM BALANCE & TRANSITION"
  (16 Jan), "HANDSTAND x SOUPLESSE" (23 Jan), "ATELIER DÉBUTER LES INVERSIONS"
  (30 Jan), "WEEKEND INTENSIF SOUPLESSE" (26 Feb); Kind Yoga "Workshop :
  Pinchamayurasana" (20 Dec); Centre Sivananda "Atelier Posture sur la tête" (23 Jan) and "Atelier Extensions"
  (30 Jan); Baba "Intensif 5h Backbends" (12 Dec) and "Intensif flexibilité – Hanches &
  Backbends" (30 Jan); Kind Yoga "Masterclass Torsions et Backbends" (24 Jan);
  Naya's weekly "Arm Balances", "Equilibres & Inversions", "Inversions & Flow".

## 5. What is shown for each class

| Field | Rule | Platform |
|---|---|---|
| **Teacher** | bsport: if there's a **substitute** (`coach_override`), show the substitute — or "Substitute" if their name is unknown — never the regular teacher. Last name "." → first name only. Mindbody, Eversports: whoever the schedule shows. | all |
| **Substitute** label | Shown in the teacher box when bsport says there's a substitute. Mindbody and Eversports give no substitute info → never shown. | bsport only |
| **Class name** | bsport: `name_override` (studio renamed that one class) wins over the usual name. | all |
| **Full** badge | bsport: `full: true`. Mindbody new widget, Eversports: no spots left. Bandha (old widget): the button says "Join Waitlist" / "Liste d'attente". | all |
| **Spots left** | Capacity − bookings, never below 0, counting **all** booking channels. Not shown when unknown (Bandha). | bsport, Mindbody new widget, Eversports |
| **Times** | Shown in Paris time. | all |
| **Studio name** | A link (↗) to the studio's `booking_url` from `config/studios.yaml`, opened in a new tab: its planning page, not the exact class (bsport and Mindbody give no per-class link). No `booking_url` → plain name. There is no separate "Book" button. | all |

## 6. Partner apps (Wellpass, ClassPass)

Only bsport studios give this information. Your apps are set in `app/bsport.py`:
`PARTNERS = {"wellpass": "Wellpass", "classpass": "ClassPass"}`
(other ids in the data: `usc` = Urban Sports Club, `wellhub`).

- **"Not on …" tag** (small, bottom-right corner of the card):
  - studio closed the class to **all** partner apps (`available_on_partnership: false`)
    → **"Not on partner apps"** (generic);
  - otherwise, for each of your apps: not listed for the class, or status not `LIVE`
    (e.g. `TO_BE_PUBLISHED`) → **"Not on Wellpass"** / **"Not on ClassPass"**;
  - the studio gives no per-app details → nothing is shown.
- **Partner cap** (in the "spots left" line):
  - a limit set for one app (`spot_limit`) → **"Wellpass: max N"** (the smaller of that
    limit and the combined cap);
  - only a combined limit for all partners (`partner_max_booking_count`) →
    **"Partner apps: max N"** (generic);
  - not shown if none of your apps can book the class.
- Limitation: bsport doesn't say how many current bookings came from partner apps, so the
  page shows the **cap**, not the exact number of partner spots left. With
  "13 spots left · Partner apps: max 6", you can book at most 6 through the app.
- Mindbody studios (Sputnik, Gerard Arnaud Yoga, Bandha) and Eversports studios: no
  partner info → no tag, even when a class isn't on Wellpass.
- **Exception set by hand:** `not_on_partner_apps: true` on a studio in
  `config/studios.yaml` → **every** class of that studio gets "Not on partner apps"
  (and no partner cap). Used for **Naya Studio**, which isn't on Wellpass or ClassPass at
  all. *Where:* `main.py` (`apply_studio_settings`).

## 7. Colors

- Each **studio** and each **teacher** keeps the same color every week, stored in
  `config/colors.yaml` (hue 0–359). Edit it by hand to choose a color.
- Studios are kept different from other studios, teachers from other teachers; a teacher
  may share a color with a studio.
- A new name gets the hue farthest from the ones already used in its group.
- *Where:* `app/colors.py`, `config/colors.yaml`.

## 8. Studios needing attention

- A studio that fails to load or returns **0 classes** is listed at the bottom of the page
  under "⚠️ Check these studios"; the others still run. No retries.
