# yoga-inversions

Lists a week of inversion classes (handstand, pincha, forearm stand, headstand…) at my
favourite Paris yoga studios, plus specific backbend and flexibility ateliers useful for
inversions, and builds a small web page, also published online every week.

## How to run

```bash
python3 -m venv .venv            # once
source .venv/bin/activate        # each new terminal
pip install -r requirements.txt  # once (or when requirements change)

python main.py                   # this week (Mon–Sun): prints it + writes output/index.html
python main.py --week next       # same, for Monday–Sunday of the coming week
open output/index.html           # view the page (macOS)

pytest                           # run the tests
```

The page shows Monday to Sunday of the current week, including days already past (empty
for Mindbody studios, whose widgets don't show past days); `--week next` shows the coming week.
Keywords live in `config/keywords.yaml`; edit them without touching code.

**All the rules** (what appears on the page and why) are explained in plain language in
[RULES.md](RULES.md). Update it whenever a rule changes.

## Online page

**https://carlocis.github.io/yoga-inversions/**: rebuilt automatically by GitHub Actions
(`.github/workflows/update-page.yml`). The page is public.
- **Every day at 06:17** (Paris time in winter; 07:17 in summer): the current Monday–Sunday,
  so spots left, "Full" and substitutes are at most a day old.
- **Every Sunday at 23:07** (00:07 in summer): Monday–Sunday of the coming week.
- GitHub often starts these runs **late**, sometimes by hours. Check the "generated" time
  at the top of the page.

- Rebuild it now: GitHub → **Actions** → **Update page** → **Run workflow** (pick "this"
  for the current week, the default, or "next").
- If a run fails (e.g. a test broke), GitHub emails you and the previous page stays online.
- When new teachers appear, the run saves their colors in `config/colors.yaml` and
  commits it, so run `git pull` before changing files on your Mac.
- Between morning runs the page doesn't change. Use **Run workflow** for fresher data.
- GitHub **pauses scheduled runs after 60 days without any commit** in a public repository.
  It emails you first; turn it back on in Actions → Update page → **Enable workflow**.

## Project layout

```
main.py            run this: fetch → filter → print summary → write output/index.html
config/            the files you edit
  studios.yaml       your studios (platform, ids, booking link)
  keywords.yaml      words that select classes
  colors.yaml        color of each studio/teacher (filled in automatically)
app/               the code
  bsport.py          reads bsport studios
  mindbody.py        reads Mindbody widgets
  eversports.py      reads Eversports widgets
  filters.py         keyword matching
  colors.py          picks colors
  page.html.j2       the page template (layout and styles)
tests/             automated tests (run `pytest`)
output/index.html  the generated page (not saved in git)
RULES.md           every business rule, in plain language
```

## How to add a studio

Studios using **bsport**, **Mindbody** or **Eversports** are supported.

1. Open the studio's planning/booking page in your browser.
2. View the page source (`Cmd+Option+U` in Chrome) and search (`Cmd+F`) for
   `companyId` (sometimes `company=`). The number next to it is the `company_id`.
3. Find the `establishment_id` (the specific location). Open this URL in your browser,
   replacing `<company_id>` and the dates:
   `https://api.production.bsport.io/book/v1/offer/?company=<company_id>&min_date=2026-12-01&max_date=2026-12-07`
   Look at the `"establishment"` numbers on classes you know are at your location.
   If you leave `establishment_id` out, all of the company's locations are kept.
4. Add it to `config/studios.yaml`:

```yaml
  - name: "My New Studio"
    platform: bsport
    company_id: 1234
    establishment_id: 5678
    booking_url: "https://example.com/planning"
```

   `booking_url` is optional: on the page, the studio's name links to it (it opens in a
   new tab). Use the studio's planning/booking page.
5. Run `python main.py`. If the studio fails or returns 0 classes, it is listed under
   "⚠️ Check these studios".

### Mindbody studios

Many studios embed a public Mindbody schedule widget on their planning page.

1. Open the planning page in Chrome, wait for the schedule to load, right-click it →
   **Inspect**, press `Cmd+F` and search for `widget-id`.
   - `<div class="mindbody-widget" data-widget-id="5f3349e82b">` → a **Branded Web** widget.
   - `<healcode-widget data-type="schedules" data-widget-id="2d1959470c0d">` → an older
     **healcode** widget: add `widget_kind: healcode`. If there are several, use the one
     with `data-type="schedules"` that lists the yoga classes.
   - On Wix sites the widget is inside an embedded frame, so the search may need to run
     inside that frame (pick it in the dropdown at the top of the Console tab).
2. Add it to `config/studios.yaml`:

```yaml
  - name: "My Mindbody Studio"
    platform: mindbody
    widget_id: "5f3349e82b"
    # widget_kind: healcode      # only for <healcode-widget>
    # location: "Studio name"    # only if the widget mixes several studios
    booking_url: "https://example.com/planning"
```

Studios that only link to `clients.mindbodyonline.com/classic/...` can't be read
(that page is protected by a security check).

### Eversports studios

The eversports.fr studio pages are protected by a bot check, but studios usually embed
an Eversports widget on their own planning page, which can be read.

1. Open the studio's **own** planning page (e.g. `nayastudio.paris/planning`), view the
   source (`Cmd+Option+U`) and search for `data-eversports-widget-id`.
2. Add it to `config/studios.yaml`:

```yaml
  - name: "My Eversports Studio"
    platform: eversports
    widget_id: "e30f68c6-b3e0-40bd-9a59-2cb7db24bc2e"
    booking_url: "https://example.com/planning"
```

   If the studio isn't on Wellpass/ClassPass at all, add `not_on_partner_apps: true`
   (works for any platform): every class then shows "Not on partner apps".
   It must be the **schedule** widget (there are also prices and vouchers widgets);
   otherwise the studio shows under "⚠️ Check these studios".
