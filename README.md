# Oracle Operate

Decision-support platform for Oracle Cloud ERP operations. Connects Oracle
release-readiness data, Fusion Data Intelligence (FDI) instance configuration,
and client process baselines to recommend which new features to adopt, when,
and with what business rationale.

---

## Table of contents

1. [What it does](#what-it-does)
2. [Architecture](#architecture)
3. [Prerequisites](#prerequisites)
4. [Install on the client VM](#install-on-the-client-vm)
5. [Configure FDI credentials](#configure-fdi-credentials)
6. [First-run data population](#first-run-data-population)
7. [Daily use](#daily-use)
8. [Repository layout](#repository-layout)
9. [Network access required](#network-access-required)
10. [Troubleshooting](#troubleshooting)
11. [Rotating credentials](#rotating-credentials)

---

## What it does

Four tabs, one workflow:

1. **Sense** — pulls the latest Oracle release features (25A → current) from
   `docs.oracle.com/readiness` and normalizes them into a searchable catalog.
2. **Assemble** — builds a client-specific view of what's installed: FDI
   activated functional areas, available-but-not-activated features, OAC
   dashboards, and process baselines.
3. **Recommend** — scores each release feature against the client's FDI
   footprint and produces a prioritized adoption list with effort, ROI, and
   risk rationale.
4. **Measure** — tracks adoption decisions and outcomes over time.

---

## Architecture

- **Frontend**: Streamlit (single-page app with four tabs)
- **Data layer**: SQLite (WAL mode), auto-initialized on first run
- **Engines**:
  - `oracle_scraper` — pulls release feature XLSX/HTML from `docs.oracle.com`
  - `oac_scraper` — authenticates to the client's FDI/OAC instance and
    catalogs dashboards, subject areas, datasets, and shared folders
  - `fdi_recommender` — two-pass keyword + subject-area matching, scores
    features with effort / value / risk rules
  - `autoresearch` — benchmark priors for effort and value defaults
- **Credentials**: Windows Credential Manager (via `keyring`) with `.env`
  fallback for headless runs

---

## Prerequisites

Install once on the VM (usually already present on an ODI image):

| Component | Version | Notes |
|---|---|---|
| Python | 3.11.x | <https://www.python.org/downloads/windows/>. Tick "Add python.exe to PATH" during install. |
| Google Chrome | current | Required by the OAC scraper's headless browser. <https://www.google.com/chrome/>. |
| Git | current | <https://git-scm.com/download/win>. |
| gstack `browse` binary | latest | Headless browser driver used by the OAC scraper. See step 4 in [Install](#install-on-the-client-vm). |

Verify:

```powershell
python --version          # expect 3.11.x
git --version
where chrome              # should resolve
```

---

## Install on the client VM

### 1. Clone the repository

```powershell
cd C:\apps
git clone https://github.com/saikkumar-d/Oracle_Operate.git
cd Oracle_Operate
```

If the VM uses a corporate GitHub token or SSH key, configure it first:

```powershell
git config --global credential.helper manager
```

### 2. Create the virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

### 3. Install Python dependencies

```powershell
pip install -r requirements.txt
```

Installs Streamlit, pandas/numpy/plotly (UI + data), requests/beautifulsoup4/openpyxl
(Oracle docs scraper), python-pptx/python-docx (report export), keyring (Windows
Credential Manager integration), pytest (test runner). Expect ~2 minutes on a
clean VM.

### 4. Install the gstack `browse` binary

The OAC scraper (`engines/oac_scraper.py`) drives a headless browser via the
`browse` binary distributed with gstack. The scraper looks for it at:

```
C:\Users\<user>\.claude\skills\gstack\browse\dist\browse.exe
```

Download and install gstack: <https://github.com/anthropics/gstack>.
The scraper raises a clear `FileNotFoundError` if the binary is missing.

### 5. Pick a port and register it

The project uses a shared app registry to avoid port collisions. Read the
next available port from:

```
C:\Users\<user>\Documents\app_registry.json
```

Register Oracle Operate there (e.g. 8520) before launching.

---

## Configure FDI credentials

### Option A — interactive (recommended)

Launch the app with any working port:

```powershell
cd erp_operate_platform
streamlit run app.py --server.port 8520
```

The sidebar shows **"FDI credentials not configured"**. Fill in:

- **Client name** — free-text label (e.g. `Acme Health`), shown in the UI
- **FDI instance URL** — `https://<instance>.data.analyticsapps.<region>.ocs.oraclecloud.com`
- **Username** — service account email
- **Password** — service account password

Click **Save to Windows Credential Manager**. The credentials are stored under
the service name `erp-operate-fdi` in the current Windows user's profile,
encrypted by DPAPI. They are **not written to disk in plaintext**. The app
re-uses them automatically on subsequent launches.

### Option B — headless `.env` file

For non-interactive runs (CI, scheduled scraping), copy `.env.example` to
`erp_operate_platform/.env` and fill in:

```
FDI_INSTANCE_URL=https://<instance>.data.analyticsapps.<region>.ocs.oraclecloud.com
FDI_USERNAME=<service-account-email>
FDI_PASSWORD=<service-account-password>
CLIENT_NAME=<client-label>
OAC_URL=                # optional — auto-discovered from FDI if blank
```

The `credentials` module checks the keyring first, then `.env`, then OS env.

---

## First-run data population

The SQLite DB (`erp_operate.db`) is auto-initialized on first app launch with
reference data (Oracle modules, process areas, Oracle releases 25A-25C).

To bring in the latest Oracle release features and the client's FDI catalog:

**In the app:**

- **Sense tab → "Fetch from Oracle"** — scrapes `docs.oracle.com` for the
  selected release. ~5 minutes for a full release.
- **Assemble tab → "Scrape FDI Instance"** — authenticates to the client's
  FDI/OAC and catalogs dashboards, subject areas, datasets, and shared folders.
  ~10-30 minutes depending on instance size.

**From the CLI** (headless):

```powershell
cd erp_operate_platform
python -c "from engines.oac_scraper import scrape_oac_dashboards; print(scrape_oac_dashboards())"
python -c "from engines.oracle_scraper import scrape_release; print(scrape_release('25d'))"
```

---

## Daily use

```powershell
cd C:\apps\Oracle_Operate
.\.venv\Scripts\Activate.ps1
cd erp_operate_platform
streamlit run app.py --server.port 8520
```

Open a browser at `http://localhost:8520`.

---

## Repository layout

```
erp_operate_platform/
  app.py                    # Streamlit entry point
  credentials.py            # keyring + .env credential loader
  data/
    schema.py               # SQLite schema + connection helpers
    seed.py                 # Reference data (modules, process areas, 25A-25C)
    fdi_client_config.py    # Activated/available feature template
    fdi_subject_area_map.py # Functional area <-> subject area mapping
  engines/
    oracle_scraper.py       # docs.oracle.com release scraper
    oac_scraper.py          # Client FDI/OAC instance scraper
    fdi_recommender.py      # Recommendation scoring engine
    autoresearch.py         # Benchmark priors
    enhancement.py          # Enhancement outcome engine
    process.py              # Process improvement engine
    release.py              # Release metadata + adoption history
    prediction.py           # Adoption prediction engine
  tests/                    # Pytest + scraper dev helpers
requirements.txt
.env.example
.gitignore
README.md
```

---

## Network access required

| Destination | Purpose |
|---|---|
| `pypi.org`, `files.pythonhosted.org` | pip install |
| `docs.oracle.com` | Oracle release readiness (Sense tab) |
| Client FDI host (`*.ocs.oraclecloud.com` or similar) | OAC scraper |
| `github.com` | git clone + updates |

If the VM sits behind a proxy, set:

```powershell
$env:HTTPS_PROXY = "http://proxy.corp:8080"
$env:HTTP_PROXY  = "http://proxy.corp:8080"
```

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `FileNotFoundError: Browse binary not found` | gstack not installed. See prerequisites step 4. |
| Scraper returns `Missing credentials` | Open the app → sidebar → Edit credentials. |
| `keyring` backend errors on a domain-locked box | Fall back to `.env` (the credentials module handles both). |
| Streamlit port conflict | Pick a different port (check `app_registry.json`). |
| TLS errors on `docs.oracle.com` | Corporate MITM proxy is re-signing TLS. Add the proxy CA to Python's truststore or set `REQUESTS_CA_BUNDLE`. |
| FDI login gets stuck on Acknowledge page | Expected for US Government instances — scraper auto-clicks Acknowledge. If it fails, re-run with `logging.DEBUG`. |

---

## Rotating credentials

From the app sidebar: **Edit credentials** → enter new values → **Save**.

Or from the CLI:

```powershell
python -c "from credentials import clear; clear()"
```

This removes all entries for service name `erp-operate-fdi` from Windows
Credential Manager.
