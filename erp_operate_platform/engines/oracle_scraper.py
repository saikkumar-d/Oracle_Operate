"""
Oracle Cloud Release Scraper — Fetches real release features from docs.oracle.com.
Downloads FeatureSummary.xlsx for each product area, parses features, stores in DB.
Falls back to HTML scraping if XLSX unavailable.
"""
import requests
import openpyxl
from bs4 import BeautifulSoup
from io import BytesIO
import re
import time
import logging
from datetime import datetime
from data.schema import get_db

logger = logging.getLogger(__name__)

READINESS_BASE = "https://docs.oracle.com/en/cloud/saas/readiness"

# Product areas to scrape: (name, cloud, path_template, product_code, module_id)
# path_template uses {rel} as placeholder for lowercase release id (e.g., "26a")
PRODUCT_AREAS = [
    # ── ERP / Finance ──
    ("Financials",              "fin", "erp/{rel}/fins{rel}",    "fins",   "mod_fin"),
    ("Accounting Hub",          "fin", "erp/{rel}/ah{rel}",      "ah",     "mod_fin"),
    ("Self Service Financials", "fin", "erp/{rel}/ssfin{rel}",   "ssfin",  "mod_fin"),
    ("Project Management",      "fin", "erp/{rel}/ppm{rel}",     "ppm",    "mod_ppm"),
    ("Risk Management",         "fin", "erp/{rel}/risk{rel}",    "risk",   "mod_fin"),
    # ── SCM / Procurement ──
    ("Procurement",             "scm", "scm/{rel}/proc{rel}",    "proc",   "mod_proc"),
    ("Self Service Procurement", "scm", "scm/{rel}/ssproc{rel}", "ssproc", "mod_proc"),
    ("Order Management",        "scm", "scm/{rel}/order{rel}",   "order",  "mod_scm"),
    ("Inventory Management",    "scm", "scm/{rel}/inv{rel}",     "inv",    "mod_scm"),
    ("Manufacturing",           "scm", "scm/{rel}/mfg{rel}",     "mfg",    "mod_scm"),
    ("Maintenance",             "scm", "scm/{rel}/maint{rel}",   "maint",  "mod_scm"),
    ("Product Lifecycle Mgmt",  "scm", "scm/{rel}/plm{rel}",     "plm",    "mod_scm"),
    ("Supply Planning",         "scm", "scm/{rel}/scp{rel}",     "scp",    "mod_scm"),
    ("Demand Management",       "scm", "scm/{rel}/demand{rel}",  "demand", "mod_scm"),
    ("Sales and Ops Planning",  "scm", "scm/{rel}/sop{rel}",     "sop",    "mod_scm"),
    ("Supply Chain Collaboration", "scm", "scm/{rel}/sccv{rel}", "sccv",   "mod_scm"),
    ("Warehouse Management",    "scm", "logistics/{rel}/wms{rel}",  "wms",  "mod_scm"),
    ("Transportation Management", "scm", "logistics/{rel}/otm{rel}", "otm", "mod_scm"),
    ("Global Trade Management", "scm", "logistics/{rel}/gtm{rel}",  "gtm",  "mod_scm"),
    # ── HCM Cloud ──
    ("Human Resources",         "hcm", "hcm/{rel}/hure-{rel}",   "hure",   "mod_hcm"),
    ("HCM Common",              "hcm", "hcm/{rel}/hcom-{rel}",   "hcom",   "mod_hcm"),
    ("Payroll",                 "hcm", "hcm/{rel}/payr-{rel}",   "payr",   "mod_hcm"),
    ("Benefits",                "hcm", "hcm/{rel}/benf-{rel}",   "benf",   "mod_hcm"),
    ("Compensation",            "hcm", "hcm/{rel}/comp-{rel}",   "comp",   "mod_hcm"),
    ("Talent Management",       "hcm", "hcm/{rel}/tama-{rel}",   "tama",   "mod_hcm"),
    ("Recruiting",              "hcm", "hcm/{rel}/recr-{rel}",   "recr",   "mod_hcm"),
    ("Learning and Development", "hcm", "hcm/{rel}/lear-{rel}",  "lear",   "mod_hcm"),
    ("Absence Management",      "hcm", "hcm/{rel}/amg-{rel}",    "amg",    "mod_hcm"),
    ("Time and Labor",          "hcm", "hcm/{rel}/tila-{rel}",   "tila",   "mod_hcm"),
    ("Workforce Scheduling",    "hcm", "hcm/{rel}/wosc-{rel}",   "wosc",   "mod_hcm"),
    ("Dynamic Skills",          "hcm", "hcm/{rel}/dyns-{rel}",   "dyns",   "mod_hcm"),
    ("Opportunity Marketplace", "hcm", "hcm/{rel}/opma-{rel}",   "opma",   "mod_hcm"),
    ("Oracle Me Employee Experience", "hcm", "hcm/{rel}/meex-{rel}", "meex", "mod_hcm"),
    # ── Fusion Data Intelligence (different URL pattern: analytics/{fdi_rel}/fawwn/) ──
    ("Fusion Data Intelligence", "fdi", "analytics/{fdi_rel}/fawwn", "fdi", "mod_fdi"),
    # ── Common Technologies & Platform ──
    ("Common Technologies", "tech", "common/{rel}/common{rel}", "common", "mod_tech"),
]

# Cloud groupings for the UI sub-tabs
CLOUD_GROUPS = {
    "fin": "Finance",
    "scm": "SCM",
    "hcm": "HCM",
    "fdi": "FDI",
    "tech": "Technical Changes",
}

# FDI uses a different release naming: 25A→25r1, 25B→25r2, 25C→25r3, 25D→25r4, 26A→26r1
FDI_RELEASE_MAP = {
    "25A": "25r1", "25B": "25r2", "25C": "25r3", "25D": "25r4",
    "26A": "26r1", "26B": "26r2", "26C": "26r3", "26D": "26r4",
    "24A": "24r1", "24B": "24r2", "24C": "24r3", "24D": "24r4",
}

REGULATORY_KEYWORDS = [
    "1099", "tax year", "brazil vat", "e-reporting", "fiscal document",
    "legislative", "saf-t", "jpk", "atcud", "withholding threshold",
    "tds", "gst amendment", "regulatory", "vat reform",
]

REQUEST_HEADERS = {
    "User-Agent": "ERP-Operate-Scraper/1.0 (Oracle Cloud Readiness Documentation Reader)"
}


def scrape_release(release_id, progress_callback=None):
    """
    Scrape all features for a release from Oracle docs.
    Returns dict with: success, total_features, areas_scraped, details[], error.
    """
    rel_lower = release_id.lower()
    results = {
        "success": True,
        "release_id": release_id,
        "total_features": 0,
        "areas_scraped": 0,
        "details": [],
        "error": None,
        "scrape_date": datetime.now().isoformat(),
    }

    _ensure_release_exists(release_id)

    seen_titles = set()  # Dedup across product areas
    total_areas = len(PRODUCT_AREAS)

    for i, (name, cloud, path_tmpl, product_code, module_id) in enumerate(PRODUCT_AREAS):
        if progress_callback:
            progress_callback(i, total_areas, f"Scraping {name}...")

        # FDI uses different release naming and URL base
        if "{fdi_rel}" in path_tmpl:
            fdi_rel = FDI_RELEASE_MAP.get(release_id)
            if not fdi_rel:
                continue  # No FDI mapping for this release
            base_url = f"https://docs.oracle.com/en/cloud/saas/{path_tmpl.format(fdi_rel=fdi_rel)}"
        else:
            base_url = f"{READINESS_BASE}/{path_tmpl.format(rel=rel_lower)}"

        doc_url = f"{base_url}/index.html"

        area_result = {"area": name, "cloud": cloud, "module_id": module_id, "features": 0, "method": None, "error": None}

        try:
            # FDI: single-page HTML format (no XLSX available)
            if product_code == "fdi":
                features = _fetch_fdi_features(base_url, release_id)
                area_result["method"] = "html" if features else "none"
            else:
                # Primary: try XLSX
                features = _fetch_features_xlsx(base_url)
                if features:
                    area_result["method"] = "xlsx"
                else:
                    # Fallback: HTML
                    features = _fetch_features_html(base_url, rel_lower, product_code)
                    area_result["method"] = "html" if features else "none"

            # Build title→URL map from TOC for feature-level links
            toc_url_map = _fetch_toc_url_map(base_url)
            for feat in features:
                title_key = feat["title"].strip().lower()
                if title_key in toc_url_map:
                    feat["doc_url"] = toc_url_map[title_key]
                elif not feat.get("doc_url"):
                    feat["doc_url"] = doc_url

            # Dedup and store
            new_features = []
            for feat in features:
                title_key = feat["title"].strip().lower()
                if title_key not in seen_titles:
                    seen_titles.add(title_key)
                    new_features.append(feat)

            if new_features:
                count = _upsert_features(release_id, new_features, module_id, product_code)
                area_result["features"] = count
                results["total_features"] += count
                results["areas_scraped"] += 1

        except Exception as e:
            area_result["error"] = str(e)
            logger.warning(f"Failed to scrape {name} for {release_id}: {e}")

        results["details"].append(area_result)
        time.sleep(0.5)  # Be polite to Oracle's CDN

    # Update release feature count
    conn = get_db()
    count = conn.execute(
        "SELECT COUNT(*) FROM release_features WHERE release_id = ?", (release_id,)
    ).fetchone()[0]
    conn.execute("UPDATE releases SET feature_count = ? WHERE release_id = ?", (count, release_id))
    conn.commit()

    # Log the scrape
    conn.execute(
        "INSERT INTO scrape_log (release_id, scrape_date, features_found, areas_scraped, status) "
        "VALUES (?, ?, ?, ?, ?)",
        (release_id, results["scrape_date"], results["total_features"],
         results["areas_scraped"], "success")
    )
    conn.commit()
    conn.close()

    if progress_callback:
        progress_callback(total_areas, total_areas, f"Done — {results['total_features']} features")

    return results


def get_available_releases():
    """Discover available releases from Oracle ERP + HCM readiness index pages."""
    releases = set()
    for index_page in ["erp-all.html", "hcm-all.html", "scm-all.html"]:
        try:
            resp = requests.get(f"{READINESS_BASE}/{index_page}", headers=REQUEST_HEADERS, timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            for a in soup.find_all("a", href=True):
                match = re.search(r'(?:erp|hcm|scm)/(\d{2}[a-d])/', a["href"], re.IGNORECASE)
                if match:
                    releases.add(match.group(1).upper())
        except Exception as e:
            logger.warning(f"Failed to fetch {index_page}: {e}")

    return sorted(releases)


def _fetch_features_xlsx(base_url):
    """Download and parse FeatureSummary.xlsx. Returns list of feature dicts."""
    xlsx_url = f"{base_url}/FeatureSummary.xlsx"
    try:
        resp = requests.get(xlsx_url, headers=REQUEST_HEADERS, timeout=20)
        if resp.status_code != 200:
            return []

        wb = openpyxl.load_workbook(BytesIO(resp.content))
        ws = wb.active

        # Read header to find column indices
        headers = [cell.value for cell in ws[1]]
        col_map = {}
        for idx, h in enumerate(headers):
            if h:
                h_lower = h.strip().lower()
                if "module" in h_lower:
                    col_map["module"] = idx
                elif "feature" in h_lower and "impact" not in h_lower:
                    col_map["feature"] = idx
                elif "impact" in h_lower:
                    col_map["impact"] = idx
                elif "action" in h_lower or "enable" in h_lower:
                    col_map["action"] = idx

        if "feature" not in col_map:
            return []

        features = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            title = row[col_map["feature"]] if col_map.get("feature") is not None else None
            if not title or not title.strip():
                continue

            title = title.strip()

            # Skip bug fix collection entries
            if "bug fix" in title.lower():
                continue

            module_sub = row[col_map["module"]].strip() if col_map.get("module") is not None and row[col_map["module"]] else ""
            impact = row[col_map["impact"]].strip() if col_map.get("impact") is not None and row[col_map["impact"]] else ""
            action = row[col_map["action"]].strip() if col_map.get("action") is not None and row[col_map["action"]] else ""

            change_type = _derive_change_type(title, impact, action)

            features.append({
                "title": title,
                "description": f"{module_sub}: {title}" if module_sub else title,
                "change_type": change_type,
                "module_subcategory": module_sub,
                "impact": impact,
                "action_to_enable": action,
            })

        wb.close()
        return features

    except Exception as e:
        logger.debug(f"XLSX fetch failed for {xlsx_url}: {e}")
        return []


def _fetch_fdi_features(base_url, release_id):
    """Parse FDI single-page What's New document.
    FDI puts all releases on one page. Features are in tables with Feature/Description columns.
    We scope to tables within the target release section only."""
    try:
        resp = requests.get(f"{base_url}/index.html", headers=REQUEST_HEADERS, timeout=20)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        fdi_rel = FDI_RELEASE_MAP.get(release_id, "")
        if not fdi_rel:
            return []

        # FDI version display format: "25r4" → "25.R4"
        version_display = fdi_rel.replace("r", ".R")

        # Strategy: walk all elements in order, track which release section we're in,
        # and collect feature tables only from the target release section.
        features = []
        in_target_release = False
        current_subsection = "Platform"
        all_versions = [v.replace("r", ".R") for v in FDI_RELEASE_MAP.values()]

        for elem in soup.find_all(['p', 'div', 'table']):
            text = elem.get_text(strip=True) if elem.name != 'table' else ""

            # Detect release section boundaries — a <p> or <div> whose text is just the version
            if elem.name in ('p', 'div') and text in all_versions:
                in_target_release = (text == version_display)
                current_subsection = "Platform"
                continue

            if not in_target_release:
                continue

            # Track subsection names (e.g., "Oracle Fusion ERP Analytics")
            if elem.name in ('p', 'div') and 'Analytics' in text and len(text) < 80:
                current_subsection = " ".join(text.replace("Oracle Fusion ", "").replace("Oracle ", "").split()).strip()
                continue
            if elem.name in ('p', 'div') and text.startswith("Platform") and len(text) < 60:
                current_subsection = "Platform"
                continue

            # Parse feature tables
            if elem.name == 'table':
                rows = elem.find_all('tr')
                if len(rows) < 2:
                    continue
                header = rows[0].get_text(strip=True).lower()
                if 'feature' not in header:
                    continue
                for row in rows[1:]:
                    cells = row.find_all('td')
                    if len(cells) >= 2:
                        title_cell = cells[0]
                        title = " ".join(title_cell.get_text(strip=True).split())
                        desc = " ".join(cells[1].get_text(strip=True).split())[:200]
                        if title and len(title) > 10:
                            # Use the cell's id attribute as an anchor fragment
                            cell_id = title_cell.get('id', '')
                            if cell_id:
                                feat_url = f"{base_url}/index.html#{cell_id}"
                            else:
                                feat_url = f"{base_url}/index.html"
                            features.append({
                                "title": title,
                                "description": desc if desc else title,
                                "change_type": _derive_change_type(title, "", ""),
                                "module_subcategory": current_subsection,
                                "doc_url": feat_url,
                            })

        return features

    except Exception as e:
        logger.debug(f"FDI fetch failed for {base_url}: {e}")
        return []


def _fetch_toc_url_map(base_url):
    """Fetch the TOC page and build a lowercase-title → absolute-URL map for each feature."""
    toc_url = f"{base_url}/toc.htm"
    url_map = {}
    try:
        resp = requests.get(toc_url, headers=REQUEST_HEADERS, timeout=15)
        if resp.status_code != 200:
            return url_map

        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            text = a.get_text(strip=True)
            href = a["href"]
            # Feature detail pages have -f or -t followed by digits, and meaningful titles
            if text and len(text) > 10 and ".htm" in href:
                # Strip the anchor fragment for the URL
                page = href.split("#")[0]
                abs_url = f"{base_url}/{page}"
                url_map[text.strip().lower()] = abs_url
    except Exception as e:
        logger.debug(f"TOC fetch failed for {toc_url}: {e}")

    return url_map


def _fetch_features_html(base_url, rel_lower, product_code):
    """Fallback: parse the TOC page to find feature titles."""
    toc_url = f"{base_url}/toc.htm"
    try:
        resp = requests.get(toc_url, headers=REQUEST_HEADERS, timeout=15)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        features = []

        # Find all links that look like feature titles (in TOC, features are list items)
        for a in soup.find_all("a", href=True):
            text = a.get_text(strip=True)
            href = a["href"]

            # Skip navigation, headers, and non-feature links
            if not text or len(text) < 10:
                continue
            if text.lower() in ("previous", "next", "table of contents", "feature summary"):
                continue
            if "index.html" in href or "toc.htm" in href:
                continue
            if "bug fix" in text.lower():
                continue

            # Feature pages have patterns like "26A-fin-wn-..." or section pages
            # We want individual features, not section headers
            if re.match(r'.*-wn-[tf]\d+', href):
                features.append({
                    "title": text,
                    "description": text,
                    "change_type": _derive_change_type(text, "", ""),
                    "module_subcategory": "",
                    "impact": "",
                    "action_to_enable": "",
                })

        return features

    except Exception as e:
        logger.debug(f"HTML fetch failed for {toc_url}: {e}")
        return []


def _derive_change_type(title, impact, action):
    """Determine change_type from feature metadata."""
    title_lower = title.lower()

    # Check for regulatory keywords first
    for kw in REGULATORY_KEYWORDS:
        if kw in title_lower:
            return "regulatory"

    # Use Impact + Action fields if available
    if action and impact:
        # Features requiring opt-in or setup are typically new
        if action in ("Opt In", "Setup Required", "Opt In plus Setup", "Service Request Required"):
            return "new"
        # Small-scale auto-enabled changes are enhancements
        if impact == "Small scale" and action == "None":
            return "enhanced"
        if impact == "Larger scale":
            return "enhanced"

    # Keyword heuristics for when metadata is sparse
    if any(kw in title_lower for kw in ["ai agent", "generative ai", "predictive", "autonomous"]):
        return "new"
    if "redwood:" in title_lower and any(kw in title_lower for kw in ["new", "create", "set up", "landing page"]):
        return "new"
    if "redwood:" in title_lower:
        return "enhanced"

    return "new"  # Default to new for features we can't classify


def _upsert_features(release_id, features, module_id, product_code):
    """Insert or replace features in release_features table. Returns count."""
    conn = get_db()
    count = 0

    for i, feat in enumerate(features):
        feature_id = f"f{release_id.lower()}_{product_code}_s{i + 1:03d}"

        conn.execute(
            """INSERT OR REPLACE INTO release_features
               (feature_id, release_id, module_id, title, description, change_type,
                doc_url, subcategory, ai_classification, impact_score, roi_estimate,
                effort_hours, adoption_status, affected_configs)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', 0, 0, 0, 'not_evaluated', NULL)""",
            (feature_id, release_id, module_id, feat["title"], feat["description"],
             feat["change_type"], feat.get("doc_url", ""),
             feat.get("module_subcategory", ""))
        )
        count += 1

    conn.commit()
    conn.close()
    return count


def _ensure_release_exists(release_id):
    """Create release row if it doesn't exist."""
    conn = get_db()
    existing = conn.execute(
        "SELECT release_id FROM releases WHERE release_id = ?", (release_id,)
    ).fetchone()

    if not existing:
        conn.execute(
            "INSERT INTO releases (release_id, release_name, release_date, feature_count, status) "
            "VALUES (?, ?, ?, 0, 'upcoming')",
            (release_id, f"Oracle Cloud {release_id}", datetime.now().strftime("%Y-%m-%d"))
        )
        conn.commit()
    conn.close()


def get_last_scrape(release_id):
    """Get the last scrape log entry for a release."""
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM scrape_log WHERE release_id = ? ORDER BY scrape_date DESC LIMIT 1",
        (release_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_module_ids_for_cloud(cloud_key):
    """Return the set of module_ids that belong to a cloud group."""
    return {pa[4] for pa in PRODUCT_AREAS if pa[1] == cloud_key}
