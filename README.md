# Cyber Intelligence Scraper

A Python command-line tool that collects cybersecurity advisories, known exploited vulnerabilities and threat-actor profiles from US government, industry and academic websites, stores them in a local SQLite database, and writes an HTML summary report. It also holds the Manim animations made from this research (see [manimgl animations](#manimgl-animations)).

![Terminal: python main.py --sources mitre --report saves 193 threat actors from MITRE ATT&CK, then docs/list_threat_actors.py prints the first five with their ATT&CK group IDs and aliases](docs/screenshots/mitre-run.png)

*A real run on 2026-11-05: the MITRE ATT&CK scraper saved 193 threat-actor groups, read back with [`docs/list_threat_actors.py`](docs/list_threat_actors.py).*

## What works today

Most of the sites this scraper was written for have since moved their pages or block scripted requests. A full `python main.py --report` run on 2027-01-01 (Python 3.14, from a home connection) gave:

| `--sources` key | Sites | Result on 2027-01-01 |
|---|---|---|
| `mitre` | MITRE ATT&CK (the `enterprise-attack.json` file in [mitre/cti](https://github.com/mitre/cti)) | **195 threat actors saved**, 15 of them retired by ATT&CK (see [Known issues](#known-issues)) |
| `us-cert` | CISA Known Exploited Vulnerabilities page, US-CERT alerts | 0 (the catalog page loads but has no table any more; the alerts address redirects to CISA's advisories page, which parses to 0 items) |
| `cisa-dhs` | CISA Known Exploited Vulnerabilities page, alerts, bulletins | 0 (same catalog page and alerts redirect as `us-cert`; the bulletins address redirects to CISA's bulletins page, which parses to 0 items) |
| `fbi-cyber` | FBI cyber alerts, PINs, FLASH reports, IC3 | 0 (the FBI alerts page returned 503, then timed out; the PIN and FLASH pages 404; IC3 loads but parses 0 items) |
| `nsa-dod` | NSA advisories and alerts, US Cyber Command, DC3 | 0 (all four pages return 403) |
| `nist-standards` | NIST CSF updates, NVD, NCCoE, SP 800 publications | 0 (CSF and NVD parse 0 items; NCCoE 403; SP 800 page 404) |
| `research-academic` | SEI, CERIAS, Stanford Cyber Initiative, DARPA I2O | 0 (all four pages 404) |
| `industry-orgs` | SANS ISC, Cyber Threat Alliance, CIS, FS-ISAC, MS-ISAC, FIRST, CERT/CC | 0 (SANS, CIS, FS-ISAC, MS-ISAC and CERT/CC load but parse 0 items; FIRST 404s; Cyber Threat Alliance closes the connection) |

Since the first check on 2026-11-05, the three CISA pages have stopped returning 403, but none of them has the markup the scrapers look for: the catalog page now lists entries as `c-teaser` articles (20 on the first load), not in the `usa-table` the scrapers search for. `www.dc3.mil` didn't resolve on 2026-12-13 but returns 403 again now. The FBI alerts page was a 404 on both earlier checks.

CISA still publishes the same catalog as a JSON feed (`https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json`, 1,883 entries on 2027-01-01, catalog version 2026.12.31), so the vulnerability scrapers could be pointed there.

## How it fits together

```mermaid
flowchart LR
    CLI["main.py<br/>--sources --report --schedule --output"] --> S["scrapers/*.py<br/>8 scraper classes"]
    S -->|"BaseScraper.get_page()<br/>requests + BeautifulSoup"| W[("Source websites<br/>and MITRE JSON")]
    S -->|"BaseScraper.save_data()"| DB["utils/database.py<br/>SQLAlchemy models"]
    DB --> F[("data/cyber_intel.db<br/>SQLite")]
    CLI -->|"--report"| R["utils/report.py<br/>pandas"]
    R --> F
    R --> H["cyber_intel_report_TIMESTAMP.html"]
    DB -->|"export_to_json()"| J["vulnerabilities / alerts /<br/>threat_actors / incidents .json"]
```

- `main.py` builds the eight scrapers, runs the ones you pick (all by default), and optionally writes a report. `--schedule N` runs once, then again every N hours until you stop it.
- Every scraper inherits `BaseScraper`, which fetches pages with three tries and an increasing pause between them, parses HTML, and tags each record with its source and scrape time before saving.
- `Database` stores four record types in `data/cyber_intel.db`: vulnerabilities, alerts, threat actors and incidents. Scraping a source again updates the rows it already has, so `scrape_date` is the last time a record was seen.
- The report shows a count for each type, the 20 most recent vulnerabilities and the 10 most recent alerts.

## Setup

Tested with Python 3.14.

```sh
git clone https://github.com/cadeKukk/cyber_intel_scraper.git
cd cyber_intel_scraper
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install requests beautifulsoup4 pandas python-dotenv schedule colorlog sqlalchemy
```

Those seven packages are the ones the code imports. `requirements.txt` pins 2023 versions; `pip install -r requirements.txt` fails on Python 3.14 because pandas 2.1.1 has no wheel for it and doesn't build. It also lists four packages nothing imports (tqdm, feedparser, aiohttp, pycountry). It may still work on the older Python versions those pins were made for; that hasn't been checked.

No API keys or environment variables are needed.

## Usage

```sh
python main.py                                    # run every scraper once
python main.py --sources mitre --report           # one source, then an HTML report
python main.py --sources us-cert cisa-dhs         # several sources (keys from the table above)
python main.py --schedule 24 --report             # run now, then every 24 hours
python main.py --report --output reports          # put the report in ./reports
```

- Unknown `--sources` keys are skipped without an error; if none of them is valid, the run stops and logs the list of valid keys.
- `--output` only sets where the report goes (default `data/`). The database is always `data/cyber_intel.db`.

### Reading the data

```python
from utils.database import Database

db = Database()                                   # opens data/cyber_intel.db
actors = db.get_threat_actors(limit=10)           # sorted by name
vulns = db.get_vulnerabilities(limit=10)          # optional filters: cve_id=, source=
alerts = db.get_alerts(source="US-CERT")          # newest first
paths = db.export_to_json(output_dir="exports")   # one JSON file per record type
```

`get_threat_actors` also takes `country=`, but the MITRE data doesn't include a country, so that filter currently returns nothing.

### Offline report demo

![Report template populated with explicitly fictional records](docs/screenshots/report.png)

[`docs/sample-report.html`](docs/sample-report.html) is the report generator's output for one made-up vulnerability and one made-up alert, so you can see the layout without scraping anything. Regenerate it with `python docs/demo_report.py` (needs pandas only; it doesn't open the database or contact any site).

## Known issues

- Only the MITRE scraper returns data right now (see [What works today](#what-works-today)).
- MITRE threat actors get a `source_url` built from the STIX ID (`/groups/intrusion-set--…`), which 404s. The ATT&CK group ID (`G0006` etc.) ends up in `capabilities`; `https://attack.mitre.org/groups/G0006/` is the working link. `country`, `motivation`, `first_seen` and `last_seen` are always empty because the JSON doesn't carry them.
- No scraper writes incidents, so that table stays empty.
- The report's "Data Sources" list is fixed text and names sites this tool doesn't scrape (ENISA, NCSC, ThreatPost).
- Requests use a fixed Chrome 91 user agent and don't check robots.txt; the only delays are between retries.
- The MITRE file keeps groups that ATT&CK has retired, and the scraper saves them like the rest. On 2027-01-01 that was 15 of the 195: 6 revoked in favour of another group (`APT34` is now `OilRig`, `UNC2452` is now `APT29`) and 9 deprecated. Nothing in the saved row marks them.
- Databases filled before scrapers updated rows in place keep their old duplicates. Delete `data/cyber_intel.db` and scrape again to start clean.

## manimgl animations

`manimgl animations/` holds [3Blue1Brown manim](https://github.com/3b1b/manim) (`manimgl`) scenes built from this research. They use numbers typed into the scripts, not the database, and the scripts don't cite where those numbers come from, so read the charts as slides from a presentation, not as data.

| | |
|---|---|
| ![Org chart titled U.S. Cybersecurity Organization: an Executive box above DHS, DoD, DoJ, ODNI, State and JCC, each with its agencies below](docs/stills/org-chart.png) | ![Three stacked boxes listing high-tier, medium-tier and low-tier threats with three examples each](docs/stills/threat-tiers.png) |
| `JCC.py` · `CyberSecurityOrgChart` | `CTHREAT.py` · `CyberThreatTiers` |
| ![A five by five grid titled Cyber Threat Matrix with impact and likelihood axes and nine labelled threat types placed on it](docs/stills/threat-matrix.png) | ![Pie chart titled Total Cyber Attacks, 800,944 reported incidents (2024), split into eight labelled incident types](docs/stills/attacks-by-type.png) |
| `CTHREAT.py` · `SimpleThreatMatrix` | `cyberdif.py` · `CyberAttacksPieChart` |
| ![Pie chart and legend titled Primary Nation-State Actors with five slices and named groups under each](docs/stills/attack-origins.png) | ![Pie chart and legend of target categories under the heading Critical Infrastructure: 92% of monetary cost](docs/stills/terror-targets.png) |
| `terror.py` · `AttackOriginsPieChart` | `cyberterror.py` · `CyberTerrorTargets` |
| ![Six coloured tiles under the heading Target Sectors: energy, government, financial, healthcare, transportation and water systems](docs/stills/target-sectors.png) | ![A scrolling list of cybersecurity organisations and their acronyms beside a QR code](docs/stills/sources.png) |
| `simple_terror.py` · `CyberTerrorismScene` | `ters.py` · `CybersecuritySources` |

*One frame from each scene, rendered on 2026-11-24 with ManimGL 1.7.2 on Python 3.11. Labels that overlap here overlap in the animations too.*

| File | Scenes |
|---|---|
| `CTHREAT.py` | `CyberThreatTiers`, `SimpleThreatMatrix` |
| `JCC.py` | `CyberSecurityOrgChart` (US cybersecurity organisations) |
| `cyberdif.py` | `CyberAttacksPieChart` (2024 reported incidents by type), `CyberStatisticsScene` (a closing text card) |
| `cyberterror.py` | `CyberTerrorTargets` |
| `terror.py` | `AttackOriginsPieChart` (nation-state actors) |
| `simple_terror.py` | `CyberTerrorismScene` |
| `ters.py` | `CybersecuritySources` (source list with a QR code, `CYBER.png`) |
| `run_terror.py` | Runs `simple_terror.py` through a virtualenv at a fixed path on the author's machine |
| `terror.html` | A React + Recharts dashboard component (JSX, despite the `.html` name) |

All nine scenes render without LaTeX (they use `Text`, not `Tex`). To render one to a video file:

```sh
pip install manimgl          # needs ffmpeg on your PATH
cd "manimgl animations"      # ters.py loads CYBER.png from the current folder
manimgl CTHREAT.py CyberThreatTiers -w --hd
```

The video is written to `videos/CyberThreatTiers.mp4` in that folder. Leave out `-w` to open a preview window instead.

## Project structure

```
main.py                  command-line entry point
scrapers/                BaseScraper and one module per source group
utils/database.py        SQLAlchemy models and query/export helpers
utils/report.py          HTML report
utils/logger.py          console logging (coloured in a terminal)
docs/                    offline report demo, threat-actor listing script, screenshots, animation stills
tests/                   database tests (`python -m unittest discover tests`)
manimgl animations/      Manim scenes from the same research
```

## Adding a source

Create a class in `scrapers/` that inherits `BaseScraper`, set `source_name` and `base_url`, implement `scrape()` to collect a list of dicts whose keys match the columns in `utils/database.py`, and pass them to `self.save_data(items, "vulnerability" | "alert" | "threat_actor" | "incident")`. Then add it to the `scrapers` dictionary in `run_scrapers()` in `main.py` under the key you want for `--sources`.

```python
from scrapers.base_scraper import BaseScraper

class ExampleScraper(BaseScraper):
    def __init__(self, db):
        super().__init__(db)
        self.source_name = "Example"
        self.base_url = "https://example.com"

    def scrape(self):
        soup = self.parse_html(self.get_page(self.base_url + "/advisories"))
        items = []  # build dicts with title, url, published_date, summary ...
        return self.save_data(items, "alert")
```

Check that a site allows automated access before adding it, and credit the source when you use what it publishes.
