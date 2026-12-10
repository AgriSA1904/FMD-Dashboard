# FMD vaccine dashboard, project handover.

This document hands the AgriCulture South Africa Foot and Mouth Disease vaccine dashboard over to a new operator. It assumes you have never seen the project before. Work through it in order. Everything you need to run the project on your own, including setting up your own scheduled ingests and publishing to GitHub, is here.

Handover prepared 22 September 2026, at the close of session 76c.

---

## 1. What this project is.

We consolidate Foot and Mouth Disease vaccine rollout and disease figures from the nine South African provinces into a single long-format CSV, and rebuild a public HTML dashboard from it.

**Who reads it.** The FMD Industry Coordination Council, which meets and is presented to each Friday. The Minister of Agriculture and the Department of Agriculture. AgriSA leadership and the broader livestock sector. Everything we produce must stand up at executive level. No raw analyst views.

**Where it is published.** https://agrisa1904.github.io/FMD-Dashboard/

The Industry Coordination Council's own weekly update now links to this dashboard as its live vaccine rollout reference, so it is a cited public source. Accuracy matters more than speed.

**Cadence.** Provincial Joint Operations Committees meet weekly. Consolidated submissions arrive in the inbox through the week, heaviest on Thursday and Friday. We run an ingest every weekday afternoon.

---

## 2. Access and prerequisites.

Before your first run, confirm you have all of the following.

**The project folder.** `C:\Users\Jason\OneDrive - AgriSA\FMD Vaccine Data`

Connect this as your working folder. In a sandboxed shell it mounts at a path like `/sessions/<session-name>/mnt/FMD Vaccine Data/`. The file tools (Read, Write, Edit, Glob, Grep) use the Windows path directly. Shell commands use the mount path. Translate between them, do not mix them in one command.

**OneDrive Files-on-Demand.** Some files are cloud-only and not on disk. If a shell command fails on a path that clearly exists, open the file with the Read tool first, which downloads it, then retry the shell command. Do not bulk-download the whole folder.

**Python packages.** `openpyxl`, `pypdf`, `python-docx`, `python-pptx` are all available in the sandbox. Use `pypdf`, never `pypdf2`. Use `openpyxl` with `data_only=True` so you read cached values rather than formula strings.

**GitHub credentials.** A personal access token lives in `scripts/github_config.json`, along with the owner, repo and branch. Read it at run time. Never paste the token into a document, a commit, a log, or a chat message. If it ever leaks, rotate it in GitHub immediately and update that file.

**Note on the repo name.** The config file says `fmd-dashboard` in lowercase. The repository was renamed to `FMD-Dashboard` with a capital D. Both work because GitHub follows the redirect, but use the capitalised form in new clone commands.

---

## 3. File layout.

```
FMD Vaccine Data/                       the project root
├── CLAUDE.md                           project memory, read automatically at session start
├── HANDOVER.md                         this document
├── README.md                           human-facing workflow guide
├── master_data.csv                     single source of truth, long format
├── FMD_Dashboard.html                  the built dashboard, never edit by hand
├── memory_update.md                    running state: row count, snapshot, parked items
├── change_log.md                       full ingest history, newest at the bottom
├── FMD_Intake_Template.xlsx            per-province per-week submission template
├── FMD_Master_Template_v2.xlsx         consolidated weekly template for the AgriSA desk
├── scripts/
│   ├── build_dashboard.py              the rebuild engine, 1,296 lines
│   ├── dashboard_template.html         the HTML shell the build injects data into
│   ├── github_config.json              token, owner, repo, branch
│   └── *.bak_*                         template backups, keep them
├── inbox/                              new submissions land here
│   ├── Eastern Cape/  Free State/  Gauteng/  KZN/  Limpopo/
│   ├── Mpumalanga/  North West/  Northern Cape/  Western Cape/
│   ├── ICC Reports/                    national Industry Coordination Council PDFs
│   ├── Ministerial Updates/            media statements and gazettes
│   ├── Portfolio Committee Presentations/
│   ├── MPO/                            Milk Producers Organisation weekly dairy update
│   ├── RMIS/                           Red Meat Industry Service feedlot exports
│   ├── SAPPO/
│   └── AgriSA Summary and Outcomes - FMD Weekly Engagement/
├── archive/YYYY-MM-DD/                 processed submissions, by ingest date
└── DD MMM YYYY/                        legacy weekly folders in the root
```

The project root also holds a large number of historical one-off files from earlier sessions, including `patch_*.py` scripts and dated extracts. Ignore them. They are kept for audit only and none of them are part of the current pipeline.

---

## 4. The data model.

### Schema.

`master_data.csv` has fifteen columns, in this exact order.

```
effective_date, province, metric_category, metric, vaccine_type, vet_channel,
value, unit, source_file, source_org, submitted_date, ingested_date,
version, superseded_by, notes
```

### Field conventions.

**effective_date.** The as-at date the figures describe, in `YYYY-MM-DD`. Not the date you ingested them, and not the date the document was sent. If a document is dated 22 September but its table header says "as at 14 September", the effective date is 14 September.

**province.** One of `EC, FS, GP, KZN, LP, MP, NW, NC, WC`, or `national`.

**metric_category.** One of `disease, vaccine_receipt, vaccine_admin, animals_vaccinated, classification, operations, logistics, policy, herd_data`.

**value.** Leave the cell blank if the figure was not reported. Use `0` only for a genuine reported zero. This distinction matters, because a blank is carried forward by the build and a zero is not.

**version and superseded_by.** Never overwrite a row. If a figure is corrected, set `superseded_by` on the old row and append a new row with the corrected value and an incremented `version`.

**notes.** Use it generously. Every conflict, every assumption, every arithmetic cross-check belongs here. Future operators rely on it.

### Handling conflicting sources.

When two sources report different values for the same province, date and metric, **keep both rows and flag the conflict in `notes`**. Do not choose one and discard the other. The dashboard's tie-break will surface one of them, and the note tells the next operator why the other exists.

This happens constantly. The Western Cape currently has three different "received" figures from three bodies. All three are held.

### Source organisation codes.

| Code | Description | Programme source |
|---|---|---|
| AgriSA-NAT | AgriSA consolidated weekly national xlsx | Yes |
| ICC, FMD-ICC | Industry Coordination Council PDFs | Yes |
| Ministry | Department of Agriculture statements, gazettes, Portfolio Committee packs | Yes |
| EC-DRDAR | Eastern Cape Rural Development and Agrarian Reform | Yes |
| FS-JOC, FS-DRDAR, FS-DARDLEA, FS-Landbou | Free State channels | Yes |
| GP-GDARD | Gauteng Agriculture and Rural Development | Yes |
| LP-LDARD | Limpopo Agriculture and Rural Development | Yes |
| MP-DVS | Mpumalanga Director of Veterinary Services | Yes |
| NW-RPO | North West Red Meat Producers Organisation, the de facto North West channel | Yes |
| NC-DALRRD, KZN-DARD, WC-DoA | Provincial departments | Yes |
| WC-GIS | Western Cape GIS portal | Yes |
| MPO | Milk Producers Organisation, dairy | No |
| RPO, AWC-RPO | Red Meat Producers Organisation | No |
| RMIS | Red Meat Industry Service, feedlot vaccine orders | No |

"Programme source" means the source is in the `PROGRAMME_SOURCES` frozenset in `build_dashboard.py`, and therefore drives the dashboard's headline figures and the weekly time-series axis. Commodity body submissions are held in the master for province-level analysis but do not advance the national headline unless the Industry Coordination Council agrees.

The `MINISTRY_ICC_ALIASES` set normalises `ICC`, `FMD-ICC`, `AgriSA-ICC`, `Ministerial` and `DAFF` onto a single canonical source, `Ministry`, at build time. The raw CSV keeps whatever you wrote. That normalisation happens only inside the build.

### Common metric names.

`doses_received`, `doses_administered`, `doses_received_industry`, `doses_received_dairy`, `animals_vaccinated`, `animals_vaccinated_total`, `animals_vaccinated_dose1`, `animals_vaccinated_district`, `primary_vaccinations`, `booster_vaccinations`, `positive_cases`, `suspected_cases`, `negative_cases`, `pending_cases`, `dairy_cows_vaccinated`, `dairy_farms_active_fmd_prov`, `dairy_farms_fmd_total`, `controlled_slaughter`, `vaccine_balance`, `vaccine_wastage`, `vaccination_sites`, `feedlot_vaccine_orders`, `herd_cattle`, `doses_procured`.

Policy and governance events use `metric_category = policy`, an event-style metric name such as `section10_scheme_published`, `value = 1`, and `unit = event`, with the full detail in `notes`.

**Before inventing a new metric name, grep the master for something close.** Name drift is the single most damaging thing you can do to this dataset, for the reason set out in section 9.

---

## 5. The daily workflow.

Run this every weekday afternoon.

### Step 1. Read the current state.

Open `memory_update.md` for the current row count, snapshot date and parked items. Open the tail of `change_log.md` to confirm what the last session ingested and what it asked the next run to do.

### Step 2. Scan the inbox.

Find everything newer than the last run. From the project root in the shell:

```bash
find inbox -type f -newermt "YYYY-MM-DD HH:MM" -printf "%TY-%Tm-%Td %TH:%TM  %s  %p\n" | sort -r
```

Check every provincial subfolder, plus `ICC Reports/`, `Ministerial Updates/`, `Portfolio Committee Presentations/`, `MPO/`, `RMIS/`, `SAPPO/`, `AgriSA Summary and Outcomes - FMD Weekly Engagement/`, and any new `DD MMM YYYY/` folder in the root.

### Step 2b. Read email attachments directly (added session 127h).

The Microsoft 365 connector can read attachments, so do not wait for Jay to save emailed documents into `inbox/`. For each FMD email found in the mailbox scan, call `read_resource` on the message, then on each non-inline attachment URI it lists. PDF, Word, PowerPoint and Excel attachments come back as text (tested on 2 Dec with the Mpumalanga VWG deck: all 23 slides, identical to the file). Ingest from that text with `source_file` set to `email: <subject> (<received date>) -> <attachment name>`, and save the extracted text to `archive/<YYYY-MM-DD>/email_<short name>.txt` so the source is kept. If the same file is already in `inbox/`, use the inbox copy instead and do not ingest twice. Image attachments (WhatsApp photos, screenshots) and image-only PDF pages do not come through as text: list those in the summary for Jay to save. Documents that never reach the mailbox (WhatsApp groups, Teams) still need Jay to drop them into `inbox/` or forward them to his own mailbox.

### Step 3. Extract the data.

Process in this priority order.

1. The consolidated weekly AgriSA xlsx, if one has arrived. This drives the headline snapshot date.
2. Provincial Joint Operations Committee xlsx and pptx files.
3. Industry Coordination Council PDFs.
4. Ministerial statements and Portfolio Committee packs.
5. Commodity body updates, being the Milk Producers Organisation and Red Meat Industry Service.
6. WhatsApp images and screenshots.

For spreadsheets use `openpyxl` with `data_only=True`. For PDFs use `pypdf`. **Always check PDFs for embedded images**, because provincial maps and case-count graphics frequently carry figures that do not appear in the extracted text. The MPO's per-province active case counts exist only in a map image.

```python
from pypdf import PdfReader
r = PdfReader(path)
for pi, p in enumerate(r.pages):
    for im in p.images:
        open(f"/tmp/p{pi+1}_{im.name}", "wb").write(im.data)
```

Then open the extracted image with the Read tool and read it visually.

**Cross-check the arithmetic every time.** If a document gives provincial figures and a national total, assert that they sum. If they do not, both the figures and the discrepancy go into the master with a note. Several real errors have been caught this way, including a transposed digit in a Mpumalanga district table.

### Step 3b. Daily RMIS industry vaccine dashboard (added session 127).

This runs every day **in addition to** the Western Cape GIS pull, never instead of it. The two sources are different data sets: the Western Cape portal is state programme data for one province; RMIS covers industry-allocated vaccine (feedlots, stud, commercial, dairy) nationally.

1. `https://rmis.co.za/fmd-vaccination-dashboard/` embeds a Shiny app at `https://rmis.shinyapps.io/rmis-industry-allocated-fmd-vaccine-distribution-website/`. Shiny sends its data over a live browser connection, so curl cannot read it. Use the built-in browser.
2. Read `rmis_dashboard.json` for `released`, `vaccine_as_at` and `cases_as_at`. Open the Shiny URL, wait about ten seconds, read `scripts/rmis_scrape.js`, set `SINCE_DOSE` to the held `vaccine_as_at` and `SINCE_CASE` to the held `cases_as_at`, and run the whole script with `javascript_tool`. If it returns "not ready", wait ten seconds and run it again.
3. Save the returned JSON verbatim to `archive/<YYYY-MM-DD>/rmis_scrape_<YYYYMMDD>.json` and check that it loads.
4. Run `python3 scripts/ingest_rmis_dashboard.py archive/<YYYY-MM-DD>/rmis_scrape_<YYYYMMDD>.json <session>`. "RMIS unchanged" means add nothing. Otherwise it backs up, asserts the cross-checks, appends RMIS rows and refreshes `rmis_dashboard.json`. Exit code 2 means a check failed and nothing was written: if told to re-read the full log, run the extractor again with `SINCE_CASE = '2000-01-01'`; otherwise record the failure and move on. Never edit figures to pass a check.
5. RMIS is not a programme source, so it never moves the headline figures. Do not save per-GLN site locations from the map. If the page is unreachable, record "RMIS dashboard unreachable" and carry on.
6. Copy `rmis_dashboard.json`, `scripts/rmis_scrape.js` and `scripts/ingest_rmis_dashboard.py` to GitHub with the other files when publishing.

Known RMIS quirks (session 127): the headline distributed card runs 513 doses above the province tables; the dairy card (25,500) exceeds the dairy district rows (18,227); district rows with the same province, sector and value (for example two Free State districts with 250 doses, sector not stated) collide on the standard dedupe key, which is why the ingest script also compares the district name.

### Step 4. Append rows to the master.

Write a small ingest script rather than editing the CSV by hand. Follow the pattern of the existing ones, which are kept in the outputs folder between sessions. Every ingest script should:

- back up the master first, to `master_data.csv.bak_<session>`
- deduplicate against the existing rows on the composite key `(effective_date, province, metric, vaccine_type, vet_channel, source_org, value)`
- append, never overwrite
- assert the arithmetic cross-checks, so the script fails loudly if a figure was misread
- print the prepared count, the new count, the duplicates skipped, and the resulting master row count

### Step 5. Rebuild the dashboard.

Run this from the project root. **Always use the importlib form.** A plain `python3 scripts/build_dashboard.py` picks up a stale Windows bytecode cache and silently produces old output.

```bash
python3 -c "import importlib.util; spec = importlib.util.spec_from_file_location('build', 'scripts/build_dashboard.py'); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); mod.build_dashboard()"
```

Confirm the output line reads `Wrote ... - validation passed`.

Be aware that `validate_output()` is shallow. It only checks that the HTML ends correctly, that no data placeholder is left behind, that `const DASHBOARD_DATA` exists, and that the script tags are balanced. It will not catch a wrong number. Verify the figures yourself, as set out in step 8.

### Step 6. Update the state files.

Rewrite `memory_update.md` with the new row count, snapshot date, the session's key findings, the current per-province table, the known data quality issues and the parked items.

Append a new section to `change_log.md` containing the session number and date, a table of sources processed, the key figures added, data quality flags, the dashboard rebuild statistics, and action items for the next run.

**Session numbering.** Sequential integers, with letter suffixes for follow-up runs on the same calendar day that materially add to or correct the previous one. The last entry is session 76c, dated 22 September 2026. Your first run will be session 77.

### Step 7. Push to GitHub.

```bash
set -e
cd /tmp && rm -rf fmd-push
TOKEN=$(python3 -c "import json; print(json.load(open('<MOUNT>/FMD Vaccine Data/scripts/github_config.json'))['token'])")
git clone --depth 1 "https://x-access-token:${TOKEN}@github.com/AgriSA1904/FMD-Dashboard.git" fmd-push -q
cd fmd-push
SRC="<MOUNT>/FMD Vaccine Data"
cp "$SRC/FMD_Dashboard.html" .
cp "$SRC/FMD_Dashboard.html" index.html
cp "$SRC/master_data.csv" .
cp "$SRC/change_log.md" .
cp "$SRC/memory_update.md" .
cp "$SRC/scripts/build_dashboard.py" scripts/build_dashboard.py
git add -A
git -c user.email="<your email>" -c user.name="AgriSA FMD Dashboard Bot" \
  commit -q -m "Session NN -- short description"
git push origin main
```

Replace `<MOUNT>` with your session's mount path. The dashboard must be copied twice, as `FMD_Dashboard.html` and as `index.html`, because GitHub Pages serves the latter. A GitHub Actions workflow publishes the site automatically after the push.

Verify the push landed:

```bash
cd /tmp/fmd-push && git fetch origin main -q && git rev-parse HEAD origin/main
```

Both hashes must match.

### Step 8. Verify.

GitHub Pages takes roughly thirty to sixty seconds to serve the new build, and caches aggressively. Load the live page with a cache-busting query string, then read the payload directly rather than trusting the visual:

```
https://agrisa1904.github.io/FMD-Dashboard/index.html?cb=<anything>
```

In the browser console, `DASHBOARD_DATA` holds the whole payload. Check the figures you just added actually appear, and that the dates on the headline cards are the dates you expect. This is how the four-month-old frozen dairy figure was eventually caught.

---

## 6. Setting up your own scheduled run.

There is an existing scheduled task called `fmd-inbox-ingest`, running weekdays at 07:42, stored at `C:\Users\Jason\Claude\Scheduled\fmd-inbox-ingest\SKILL.md`.

**Its prompt is out of date.** It has no GitHub publish step, its known-issues list is from May 2026, and it assumes a SharePoint connector that is no longer the primary access path. Do not simply inherit it. Either update it or replace it.

Create your own with the `create_scheduled_task` tool. Recommended settings:

- **taskId:** `fmd-inbox-ingest`
- **cronExpression:** `30 13 * * 1-5`, meaning weekdays at 13:30 local time. Afternoon works better than morning because most provincial submissions arrive late morning. The cron is evaluated in local time, not in coordinated universal time.
- **description:** Daily FMD inbox ingest, rebuild dashboard, publish to GitHub

Each scheduled run starts with no memory of any conversation, so the prompt must be completely self-contained. Use the following as the prompt body.

> You are running the daily Foot and Mouth Disease inbox ingest for AgriCulture South Africa.
>
> The project folder is `C:\Users\Jason\OneDrive - AgriSA\FMD Vaccine Data`. Request it as your working folder. Read `HANDOVER.md` in that folder first, then `CLAUDE.md`, then `memory_update.md` and the tail of `change_log.md`. `HANDOVER.md` contains the full workflow, the data schema, the conventions, the known traps and the publish commands. Follow it exactly.
>
> In summary, your job is to: scan `inbox/` and every subfolder for files newer than the last run; extract the data, checking PDFs for embedded images as well as text; append deduplicated rows to `master_data.csv` using a script that backs up first and asserts its arithmetic; rebuild the dashboard using the importlib command; update `memory_update.md` and `change_log.md`; and push to GitHub using the token in `scripts/github_config.json`.
>
> Rules that must not be broken. Never overwrite a row, supersede it with a version instead. When two sources disagree, keep both and flag the conflict in the notes. Leave a cell blank if the figure was not reported and use zero only for a genuine reported zero. Always rebuild via importlib, never via a plain script invocation. Always copy the dashboard to GitHub as both `FMD_Dashboard.html` and `index.html`. Never write the GitHub token into any file, log or message.
>
> All output is brand-bound by AgriCulture South Africa standards: South African English, first person plural, sentence case headings ending with full stops, no em dashes, no exclamation marks, no jargon, no abbreviated measurements.
>
> If there are no new files, do not force an ingest. Append a short change log entry recording that the inbox was checked and was empty, and stop. Producing a report of what was found is the correct fallback whenever the right action is unclear.

Scheduled tasks only run while the Claude desktop application is open. If it is closed when a task is due, the task runs at next launch. Tell whoever owns the machine, so a missed run is not mistaken for a failure.

There is also a Windows scheduled task on the machine running an older `ingest.py`. **It is broken.** It reprocesses the same static Mpumalanga file every day and pushes empty commits to GitHub. It does not advance the data. Disable it or fix it. It is not part of this pipeline.

---

## 7. Dashboard architecture.

`FMD_Dashboard.html` is generated. **Never edit it by hand.** Your changes will be destroyed at the next rebuild.

The build works like this. `build_dashboard.py` reads `master_data.csv`, applies "latest non-superseded version wins" per `(effective_date, province, metric, vaccine_type, vet_channel)`, collapses the rows into dashboard-ready shapes, serialises them to JSON, and injects them into `scripts/dashboard_template.html` as a `const DASHBOARD_DATA` object. To change the presentation, edit the template. To change what the numbers mean, edit the build script.

**Tabs.** The template uses a class-driven tab system. A `<button class="tab-btn" data-target="x">` in the nav toggles the matching `<section class="tab-section" data-tab="x">`. A generic script at the bottom wires this up, so a new static tab needs no JavaScript at all. To add one, insert the nav button before `</nav>`, the section before `</main>`, and any CSS before `</style>`.

**Embedded documents.** The vaccine order process tab embeds two PDF guides as base64 data URIs on `<a download>` links, which keeps the dashboard a single self-contained file. This is why the file is close to two megabytes. When embedding, write a script that reads and encodes the file itself. Do not attempt to type base64 content into an edit.

**Curated files the daily run maintains (session 94d).** Everything on the dashboard that is not computed from `master_data.csv` now lives in a JSON file in the project root, so the daily run can keep it current without editing the build script:

| File | Feeds | Update rule |
|---|---|---|
| `news_feed.json` | Latest news tab, related news on the Namibia tab | Every run. Append new items, keep 60. |
| `namibia_data.json` | Namibia tab | Every run when there is Namibian news. Update headline figures, regions, progression, timeline, trade, South Africa links, open questions, `last_updated`. |
| `sa_economic.json` | Economic impact boxes, national overview | When the Department, Treasury, BFAP or the Minister publishes a newer figure. One primary source per figure. |
| `policy_events.json` | Policy milestones, Ministerial and ICC tab | Only from a primary Ministry or Department source. |
| `supply_pipeline.json` | Vaccine supply pipeline, Ministerial and ICC tab | Only from primary statements, Portfolio Committee packs or the RMIS tracker. Never add Unconfirmed or Pipeline doses to the arrived total. Change `last_reviewed` whenever checked. |
| `rmis_dashboard.json` | RMIS tab (allocation log, cumulative distribution, sites by manufacturer, outbreaks by serotype, outbreak log) | Every run, but only through `scripts/ingest_rmis_dashboard.py` (step 3b in section 5). Never edit by hand. |

Back each file up as `<file>.bak_<session>` before changing it, keep it valid JSON, and follow the brand rules. The inline lists in `build_dashboard.py` are now only a fallback.

**Economic impact boxes.** Added 12 October 2026 (session 94c). The national overview's "What the outbreak is costing us." section reads `sa_economic.json`, hand-curated, one primary source per figure. Update it when the Department, Treasury or BFAP publishes a newer figure.

**The Namibia tab.** Added 12 October 2026 (session 94b). It reads `namibia_data.json` in the project root, a hand-curated file of regional context with a source link on every figure. When the daily news scan adds Namibian items, update that file too (figures, timeline, trade measures and `last_updated`). It never feeds the South African headline figures.

**Some values are hardcoded in the build script, not read from the CSV.** The vaccine supply pipeline table and the policy event banner list are both curated by hand in `build_dashboard.py`. If a new consignment arrives or a new gazette is published, you must edit those lists. The CSV alone will not update them. They are commented in place.

**Template backups.** Before any structural template change, copy the template to `scripts/dashboard_template.html.bak_<reason>`. Several such backups exist. Keep them.

---

## 8. Brand rules, not negotiable.

Every deliverable, including the dashboard, documents, emails and presentations, follows these.

- **Name.** AgriCulture South Africa for public-facing material. AgriSA for formal or legal references. Never "Agri-SA" and never "AGRISA".
- **Voice.** South African English. First person plural, so "we" and "our". Sentence case headlines ending with full stops. No em dashes. No exclamation marks. No jargon, so no "synergy", no "leverage", no "unlock value". No abbreviated measurements.
- **Colours.** Pine `#102D2D` primary. White `#FFFFFF` canvas. Charcoal `#58595B` body text. Lime `#CBD929` on dark backgrounds only, and sparingly. Lime on a light background is a breach, and one such breach was fixed on 22 September.
- **Typography.** Calibri for Word and PowerPoint. Acumin Pro for web.
- **Tone.** Authoritative, inclusive, measured, purpose-driven.

**Audience note for farmer-facing content.** Body copy must be at least sixteen pixels, steps must be visibly numbered, and flows must show arrows between steps. Farmers do not read small copy. This rule came from direct feedback and the vaccine order process tab was rebuilt to satisfy it.

---

## 9. Traps that have already cost us, learn these.

These are real failures from this project. Each one is cheap to avoid and expensive to miss.

**The Windows bytecode cache.** A plain `python3 scripts/build_dashboard.py` can silently produce stale output. Always use the importlib invocation.

**Metric name collision.** A small Mpumalanga industry receipt of 59,500 doses was filed under the generic `doses_received` metric, sharing an effective date with the province's true state total of 1,116,940. The build's date tie-break picked the smaller figure and the national headline was wrong. Fixed by renaming the metric to `doses_received_industry`. **When a secondary or channel-specific figure would share a metric name and a date with a provincial total, give it a distinct metric name.**

**Metric name drift freezing a display.** The Milk Producers Organisation changed its metric names in June. The build was still looking for the May names. The dairy farm headline cards sat on May figures for four months and the trend chart had only four data points, all from May. Nobody noticed because the cards looked plausible. Fixed by treating the variants as aliases. **When you add a figure under a new metric name, check whether the dashboard reads that concept under an older name.**

**Stale hardcoded entries.** A consignment of four million doses announced as due in early August still displayed as "Expected" in late September, and a table footer was summing arrived, expected and pipeline rows into a single total that overstated our position. **Anything hardcoded needs a date and a review, and totals must never mix confirmed and unconfirmed quantities.**

The common thread in the last three is the same: **a display path that quietly keeps serving an old value rather than showing that the new one is not being picked up.** An audit of the remaining lookups for this pattern is an open action item.

**Ambiguous document dates.** A Portfolio Committee pack presented on 22 September carried data as at 14 September. The effective date is the data date, not the presentation date.

---

## 10. Current state as at 22 September 2026.

- **Master rows:** 3,705, excluding the header.
- **Dashboard snapshot:** 18 September 2026.
- **Weekly time-series points:** 84.
- **Dashboard file size:** roughly 1.98 megabytes, dominated by the two embedded PDF guides.
- **Last commit:** `bf8c610`, session 76c.

**National programme headline.** Positive cases 2,841. Suspected 890. Doses distributed 11,815,120. Administered 9,286,829. Balance 2,528,291. Procured 16,000,000 per the Ministry.

**Per-province latest figures, programme sources only.**

| Province | Received | Animals vaccinated | Positive cases | Date |
|---|---|---|---|---|
| EC | 2,174,510 | 1,615,211 on a dose-count basis | 506 outbreaks, 228 suspected | 10 Sep |
| FS | 1,961,840 | 1,671,316 | 796 or 798, conflicting | 18 Sep |
| GP | 757,320 Ministry, 643,300 JOC | 563,694 Ministry, 527,626 JOC | 307 | 14 Sep |
| KZN | 2,414,120 | 1,758,367 | 336, stale since 5 Jun | 14 Sep |
| LP | 1,225,650 | 971,866 Ministry, 956,974 JOC | 101, or 136 including closed | 14 Sep |
| MP | 1,116,940 | 888,427 | 262, being 137 open and 125 closed | 14 Sep |
| NW | 1,665,100 | 1,482,307 doses, 1,347,844 animals | 482 | 14 Sep |
| NC | 383,560 Ministry, 333,560 JOC | 253,462 Ministry, 215,546 JOC | 40 outbreaks | 14 Sep |
| WC | 647,080 Ministry, 547,100 JOC | 522,004 Ministry, 428,657 JOC | 35 outbreaks | 14 Sep |

The 14 September Ministry figures come from the Portfolio Committee table and are now held alongside the provincial Joint Operations Committee figures for every province. The dashboard's tie-break picks whichever row sorts last for a given date, so read the two together rather than assuming the dashboard always shows the provincial figure.

---

## 11. Known data quality issues, carry these forward.

1. Northern Cape, 25 March: vaccinated 23,000 exceeds received 18,846, because of a pre-period stock draw. Expected behaviour.
2. Eastern Cape `animals_vaccinated all/all` figures are dose-count totals and double-count animals receiving more than one dose.
3. Eastern Cape, Alfred Nzo district: 450 doses labelled BVI in the spreadsheet and ARC in the presentation. Unresolved.
4. Western Cape has three received figures: 449,370 from AWC and the Red Meat Producers Organisation, 547,100 from the GIS portal, and 647,080 from the Ministry on 14 September. All three held.
5. Western Cape dairy cows, week 28 against week 29: a Milk Producers Organisation methodology change, from all species to dairy only.
6. Free State, 8 May: 466,100 DolVet doses were originally recorded as Bioaftogen. Flagged in the notes, not corrected.
7. Gauteng: OBP distributed 1,700 against administered 127,580 in an earlier template upload. Likely a column mapping error, unresolved.
8. North West holds three received figures, of which the 14 September figure of 1,665,100 is the most current.
9. North West per-municipality case detail is still not machine readable from the Red Meat Producers Organisation PDF. Three sessions have hit this.
10. Limpopo positive cases fall as cases close, from 110 to 101, because closed cases are held separately. Use the confirmed-including-closed figure of 136 when comparing with other provinces.
11. Free State, 18 September: the media release states 798 confirmed cases but the accompanying spreadsheet is unchanged from 11 September at 796. Both held, awaiting the next pack.
12. National doses procured: 16,000,000 per the 22 September Portfolio Committee against 17,000,000 per the 5 August Ministerial statement. Both held. The Industry Coordination Council is formally asking the Department to resolve exactly this.
13. The four million dose consignment announced for early August has never been confirmed as arrived. Held as "Unconfirmed" and excluded from the arrived total.
14. Eastern Cape's twenty active dairy cases include eight KwaZulu-Natal border farms placed under Eastern Cape surveillance. The province's own count is twelve.
15. The Milk Producers Organisation per-province active case map has been identical to the 19 June breakdown for every province except the Eastern Cape and Western Cape. Either a genuine plateau or a carried-forward map. Query outstanding.

---

## 12. Open items you are inheriting.

**Data and sources.**

- Milk Producers Organisation week 47 was skipped entirely. Chase it or confirm none was issued.
- Confirm with the Department whether the four million August doses arrived, and whether they sit inside the sixteen to seventeen million already reported as procured.
- Ask the Milk Producers Organisation whether the per-province active dairy case map is still being refreshed.
- Watch for Limpopo, Mpumalanga, North West and Northern Cape to start reporting dairy boosters.
- The Industry Coordination Council update covering the 11 August Ministerial Task Team meeting is more than six weeks overdue.
- Free State's 798 against 796 case count needs confirmation from the next pack.
- The consolidated AgriSA weekly spreadsheet is more than 150 days outstanding.

**Governance, from the 18 September Industry Coordination Council update.**

- Whether the Section 10 Committee has been appointed. Nominations went in during May 2026.
- The outcome of the 21 September Ministerial Task Team and veterinary working group meeting on vaccine allocation criteria.
- Whether the data consolidation meeting the Minister instructed the Department to arrange on 2 September has been convened.

**Technical.**

- Audit the remaining dashboard lookups for stale metric-name aliases. Two frozen-figure bugs were found on 22 September and a third may exist.
- Consider extending the hardcoded `policy_events` list in `build_dashboard.py` so Industry Coordination Council governance updates surface as a dashboard banner rather than only living in the CSV.
- Replace or update the outdated `fmd-inbox-ingest` scheduled task prompt.
- Disable or fix the Windows scheduled task that pushes empty commits.
- A Claude artifact copy of the dashboard exists at `https://claude.ai/code/artifact/c6f5c0bc-212c-4ac9-8946-8fe3f2c5a9f4` and has not been republished since session 73. Decide whether to keep it current or retire it.

---

## 13. Verification checklist for every run.

Work through this before you close a session.

- [ ] `memory_update.md` and the tail of `change_log.md` were read at the start.
- [ ] Every new inbox file was either processed or explicitly parked with a reason.
- [ ] PDFs were checked for embedded images as well as text.
- [ ] Arithmetic cross-checks passed, and any that failed are recorded in the notes.
- [ ] The master was backed up before appending.
- [ ] No row was overwritten. Conflicts are held as two rows with a note.
- [ ] The dashboard was rebuilt via importlib and validation passed.
- [ ] The figures you added actually appear in the built payload, checked rather than assumed.
- [ ] `memory_update.md` and `change_log.md` were both updated, with the correct session number.
- [ ] The dashboard was copied to GitHub as both `FMD_Dashboard.html` and `index.html`.
- [ ] The push was verified by comparing local and remote commit hashes.
- [ ] The live page was loaded with a cache-busting query string and the new figures confirmed.
- [ ] No token appears in any file, log or message.

---

## 14. When in doubt.

- Trust the latest provincial Joint Operations Committee submission over an older AgriSA national carry-forward for that province.
- If two sources disagree, capture both rows and flag the conflict. Do not silently pick one.
- If a figure looks wrong, it usually is. Check the source document before publishing it.
- Producing a report of what was found is always the correct fallback when the right action is unclear. An honest "here is what arrived and here is what I could not resolve" is far more useful to the Industry Coordination Council than a confident wrong number.
