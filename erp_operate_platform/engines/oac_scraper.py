"""
OAC Dashboard Scraper — Discovers and catalogs all dashboards, workbooks,
canvases, visualizations, and filters from an Oracle Analytics Cloud instance.

Instance-agnostic: reads credentials from .env, authenticates via headless
browser, discovers OAC home URL, then scrapes the full catalog.

Deployable at any client instance.
"""
import os
import re
import sys
import time
import shlex
import hashlib
import logging
import platform
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

# ── Resolve imports regardless of CWD ──
_PLATFORM_DIR = Path(__file__).resolve().parent.parent
if str(_PLATFORM_DIR) not in sys.path:
    sys.path.insert(0, str(_PLATFORM_DIR))

from data.schema import get_db
from data.fdi_subject_area_map import (
    get_functional_area_for_sa, PLATFORM_SUBJECT_AREAS
)

logger = logging.getLogger(__name__)

# ── Browse binary ──
_BROWSE_DIR = Path.home() / ".claude" / "skills" / "gstack" / "browse" / "dist"
_EXE_NAME = "browse.exe" if platform.system() == "Windows" else "browse"
BROWSE_BIN = _BROWSE_DIR / _EXE_NAME

# ── Timeouts (seconds) ──
TIMEOUT_DEFAULT = 30
TIMEOUT_NAV = 60        # page navigations / auth flows
TIMEOUT_DEEP = 45       # deep-scrape per dashboard

# Load from .env
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


def _check_browse_binary():
    """Verify the browse binary exists and is executable."""
    if not BROWSE_BIN.exists():
        raise FileNotFoundError(
            f"Browse binary not found at {BROWSE_BIN}. "
            f"Install gstack: https://github.com/anthropics/gstack"
        )


def _load_env():
    """Load credentials from .env file."""
    config = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                key, val = line.split("=", 1)
                config[key.strip()] = val.strip()
    return config


def _browse(cmd, timeout=None):
    """Run a browse command and return output.

    Uses shlex.split for proper argument parsing (handles quoted strings).
    """
    timeout = timeout or TIMEOUT_DEFAULT
    args = [str(BROWSE_BIN)] + shlex.split(cmd)
    result = subprocess.run(
        args,
        capture_output=True, text=True, timeout=timeout,
        encoding="utf-8", errors="replace"
    )
    if result.returncode != 0 and result.stderr.strip():
        logger.debug(f"browse stderr: {result.stderr.strip()}")
    return result.stdout.strip()


def _browse_js(js_code, timeout=None):
    """Run JavaScript in the browser via a temp file.

    All JS execution goes through this function to avoid shell escaping issues.
    Data-extraction JS should be wrapped in an IIFE with explicit return.
    """
    timeout = timeout or TIMEOUT_DEFAULT
    tmp = Path(tempfile.gettempdir()) / "oac_scrape_js.js"
    try:
        tmp.write_text(js_code, encoding="utf-8")
        result = subprocess.run(
            [str(BROWSE_BIN), "eval", str(tmp)],
            capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace"
        )
        if result.returncode != 0 and result.stderr.strip():
            logger.debug(f"browse eval stderr: {result.stderr.strip()}")
        return result.stdout.strip()
    finally:
        tmp.unlink(missing_ok=True)


def _generate_id(*parts):
    """Generate a deterministic ID from parts."""
    key = "|".join(str(p) for p in parts)
    return hashlib.md5(key.encode()).hexdigest()[:12]


def _parse_snapshot_ref(snapshot_text, role, label_contains):
    """Find the @eN reference for an element by role and label text.

    Parses browse snapshot output like:
        @e12 [textbox] "User Name"
        @e16 [button] "Sign In"
    Returns the ref (e.g. '@e12') or None.
    """
    for line in snapshot_text.splitlines():
        line = line.strip()
        if f"[{role}]" in line and label_contains.lower() in line.lower():
            match = re.match(r'(@e\d+)', line)
            if match:
                return match.group(1)
    return None


def _authenticate(instance_url, username, password):
    """Authenticate to the FDI/OAC instance via headless browser.

    Dynamically discovers form elements from the snapshot so it works
    across different IDCS page layouts. Handles the USG disclaimer
    "Acknowledge" button if present.

    Returns the OAC analytics base URL.
    """

    _browse(f"goto {instance_url}/ui/oax", timeout=TIMEOUT_NAV)
    _browse("wait --networkidle", timeout=TIMEOUT_NAV)
    time.sleep(2)

    # Check if we're on login page
    snapshot = _browse("snapshot", timeout=TIMEOUT_NAV)
    page_text = _browse("text")
    logger.debug(f"Auth page URL: {_browse('url')}")

    if "User Name" in snapshot or "Sign In" in snapshot or "signin" in _browse("url").lower():
        # Handle USG disclaimer "Acknowledge" button if present
        if "Acknowledge" in page_text:
            ack_ref = _parse_snapshot_ref(snapshot, "button", "Acknowledge")
            if ack_ref:
                logger.info(f"Clicking Acknowledge button: {ack_ref}")
                _browse(f"click {ack_ref}")
                time.sleep(2)
                snapshot = _browse("snapshot", timeout=TIMEOUT_NAV)

        # Dynamically find form elements from snapshot
        user_ref = _parse_snapshot_ref(snapshot, "textbox", "User Name")
        pass_ref = _parse_snapshot_ref(snapshot, "textbox", "Password")
        sign_ref = _parse_snapshot_ref(snapshot, "button", "Sign In")

        if not user_ref or not pass_ref or not sign_ref:
            logger.error(f"Could not find login form elements. "
                         f"user={user_ref}, pass={pass_ref}, sign={sign_ref}")
            logger.debug(f"Snapshot:\n{snapshot[:2000]}")
            raise ConnectionError(
                f"Login form elements not found. "
                f"user={user_ref}, pass={pass_ref}, sign={sign_ref}"
            )

        logger.info(f"Login form: user={user_ref}, pass={pass_ref}, sign={sign_ref}")
        _browse(f'fill {user_ref} "{username}"')
        _browse(f'fill {pass_ref} "{password}"')

        # Re-snapshot: DOM may re-render after fill, shifting element refs
        snapshot = _browse("snapshot", timeout=TIMEOUT_NAV)
        sign_ref = _parse_snapshot_ref(snapshot, "button", "Sign In")
        if not sign_ref:
            raise ConnectionError("Sign In button not found after filling credentials")
        logger.info(f"Sign In button after fill: {sign_ref}")
        _browse(f"click {sign_ref}")

        # Wait for redirect after login
        _browse("wait --networkidle", timeout=TIMEOUT_NAV)
        time.sleep(5)

    # Verify we're authenticated
    url = _browse("url")
    if "signin" in url.lower() and "oax" not in url.lower():
        # May need a second navigation after SSO redirect
        _browse(f"goto {instance_url}/ui/oax/", timeout=TIMEOUT_NAV)
        _browse("wait --networkidle", timeout=TIMEOUT_NAV)
        time.sleep(3)
        url = _browse("url")

    if "oax" not in url.lower() and "analytics" not in url.lower():
        raise ConnectionError(f"Authentication failed. Current URL: {url}")

    # Discover the OAC home URL from the links on the FDI page.
    # JS eval can't reach links in shadow DOM, so use the browse `links` command.
    # The SPA may need time to render after SSO redirect — retry up to 3 times.
    # browse outputs links as "Link Text → https://..." (Unicode arrow U+2192)
    _ARROW_SEPS = ["\u2192", "->"]

    def _split_link(line):
        for sep in _ARROW_SEPS:
            if sep in line:
                parts = line.split(sep, 1)
                if len(parts) == 2:
                    return parts[0].strip(), parts[1].strip()
        return None, None

    oac_url = ""
    for attempt in range(4):
        links_text = _browse("links")
        for link_line in links_text.splitlines():
            if "analytics" in link_line and "Home Page" in link_line:
                _, href = _split_link(link_line)
                if href:
                    oac_url = href
                    break
        if not oac_url:
            for link_line in links_text.splitlines():
                if "analytics.ocp" in link_line:
                    _, href = _split_link(link_line)
                    if href:
                        oac_url = href
                        break
        if oac_url and "analytics" in oac_url:
            break
        logger.info(f"OAC URL not found yet (attempt {attempt+1}/4), waiting for SPA render...")
        time.sleep(5)

    if not oac_url or "analytics" not in oac_url:
        raise ConnectionError(
            f"Could not discover OAC Analytics URL from FDI page after 4 attempts. "
            f"Links found:\n{links_text[:500]}"
        )

    # Strip any hash fragment or query string — we build our own query params
    oac_url = oac_url.split("#")[0].split("?")[0]

    logger.info(f"OAC URL discovered: {oac_url}")

    # Navigate to OAC via the link (not just goto) to complete SSO handshake.
    # FDI and OAC are on different subdomains; IDCS SSO needs the redirect chain.
    _browse(f"goto {oac_url}", timeout=TIMEOUT_NAV)
    _browse("wait --networkidle", timeout=TIMEOUT_NAV)
    time.sleep(3)

    # If SSO redirected to login, re-authenticate
    current_url = _browse("url")
    if "signin" in current_url.lower():
        logger.info("SSO redirect to IDCS — re-authenticating for OAC domain")
        snapshot = _browse("snapshot", timeout=TIMEOUT_NAV)
        user_ref = _parse_snapshot_ref(snapshot, "textbox", "User Name")
        pass_ref = _parse_snapshot_ref(snapshot, "textbox", "Password")
        if user_ref and pass_ref:
            _browse(f'fill {user_ref} "{username}"')
            _browse(f'fill {pass_ref} "{password}"')
            snapshot = _browse("snapshot", timeout=TIMEOUT_NAV)
            sign_ref = _parse_snapshot_ref(snapshot, "button", "Sign In")
            if sign_ref:
                _browse(f"click {sign_ref}")
                _browse("wait --networkidle", timeout=TIMEOUT_NAV)
                time.sleep(5)

    return oac_url


def _parse_tree_items(snapshot_text):
    """Parse treeitem elements from an accessibility snapshot.

    OAC uses Oracle JET web components (Shadow DOM), so JS querySelectorAll
    can't reach tree nodes. The accessibility snapshot sees through Shadow DOM.

    Snapshot lines look like:
        @e48 [treeitem] " Accounts Payable Accounts Payable"
        @e36 [treeitem] " Oracle Oracle" [expanded] [selected]

    Returns a list of dicts: {ref, name, expanded, indent}
    """
    items = []
    for line in snapshot_text.splitlines():
        match = re.match(
            r'^(\s*)(@e\d+)\s+\[treeitem\]\s+"([^"]*)"',
            line,
        )
        if match:
            indent = len(match.group(1))
            ref = match.group(2)
            raw_text = match.group(3)
            expanded = "[expanded]" in line
            # OAC accessibility text includes:
            # 1. Unicode PUA icon chars (U+E000-U+F8FF) from Oracle JET icon font
            # 2. Duplicated name: "Detail Dashboards Detail Dashboards"
            # Strip icons first, then deduplicate by words.
            cleaned = re.sub(r'[\uE000-\uF8FF]', '', raw_text).strip()
            words = cleaned.split()
            half_words = len(words) // 2
            if half_words > 0 and words[:half_words] == words[half_words:]:
                name = " ".join(words[:half_words])
            else:
                name = " ".join(words) if words else cleaned
            items.append({
                "ref": ref,
                "name": name,
                "expanded": expanded,
                "indent": indent,
            })
    return items


def _click_tree_item(name_contains, snapshot_text=None):
    """Click a treeitem by name using the accessibility snapshot.

    Returns the new snapshot after clicking and waiting for expansion.
    """
    if snapshot_text is None:
        snapshot_text = _browse("snapshot", timeout=TIMEOUT_DEFAULT)
    items = _parse_tree_items(snapshot_text)
    for item in items:
        if name_contains.lower() in item["name"].lower():
            _browse(f"click {item['ref']}")
            time.sleep(2)
            return _browse("snapshot", timeout=TIMEOUT_DEFAULT)
    logger.warning(f"Tree item containing '{name_contains}' not found")
    return snapshot_text


def _expand_all_matching(name_contains, snapshot_text):
    """Expand ALL unexpanded tree items matching a name pattern.

    Clicking one item shifts element refs in the accessibility tree, so
    this function re-snapshots after each click and re-parses to find
    the next unexpanded match. Repeats until no more matches remain.

    Guards against infinite loops: if a click doesn't change the snapshot
    (stale ref / multiple-element error), skip that item and move on.

    Returns the final snapshot after all expansions.
    """
    MAX_ITERATIONS = 20
    failed_refs = set()

    for _ in range(MAX_ITERATIONS):
        items = _parse_tree_items(snapshot_text)
        target = None
        for item in items:
            if (name_contains.lower() in item["name"].lower()
                    and not item["expanded"]
                    and item["ref"] not in failed_refs):
                target = item
                break
        if not target:
            break

        logger.debug(f"Expanding '{target['name']}' ({target['ref']})")
        _browse(f"click {target['ref']}")
        time.sleep(2)
        new_snap = _browse("snapshot", timeout=TIMEOUT_DEFAULT)

        # If the snapshot didn't change, the click failed (stale ref, etc.)
        if new_snap == snapshot_text:
            logger.warning(f"Click on {target['ref']} had no effect, skipping")
            failed_refs.add(target["ref"])
        else:
            snapshot_text = new_snap

    return snapshot_text


def _parse_list_view(snapshot_text):
    """Extract workbook/dashboard entries from the right-panel list view.

    When a catalog folder is selected (but not expanded as a tree node),
    its contents appear as rows in the right-panel list view. Each row
    in the accessibility snapshot looks like:

        @e109 [row] " Select Row Payables Toggle favorite Workbook
               Provides visibility into... ServiceAdmin Dec 10, 2025"

    Returns a list of dicts: {name, item_type, description, owner}
    """
    items = []
    for line in snapshot_text.splitlines():
        match = re.match(r'\s*@e\d+\s+\[row\]\s+"(.+?)"', line)
        if not match:
            continue
        text = match.group(1)
        if "Select All" in text or "Select Row" not in text:
            continue

        # Parse: "Select Row <NAME> Toggle favorite <TYPE> <DESC> <OWNER> <DATE>"
        name_match = re.search(
            r'Select Row\s+(.+?)\s+Toggle favorite\s+'
            r'(Workbook|Dashboard|Analysis|Folder|Report)\s*'
            r'(.*?)\s+(ServiceAdmin|System Account|\S+@\S+)\s+'
            r'(\w+ \d+, \d{4})',
            text,
        )
        if name_match:
            items.append({
                "name": name_match.group(1).strip(),
                "item_type": name_match.group(2).strip(),
                "description": name_match.group(3).strip(),
                "owner": name_match.group(4).strip(),
            })
        else:
            # Simpler fallback: just extract the name
            simple = re.search(r'Select Row\s+(.+?)\s+Toggle favorite', text)
            if simple:
                items.append({
                    "name": simple.group(1).strip(),
                    "item_type": "",
                    "description": "",
                    "owner": "",
                })

    return items


def _scrape_catalog_tree(oac_base_url):
    """Navigate to the catalog and scrape the full folder tree.

    Uses the accessibility snapshot (not JS) because OAC's Oracle JET
    components render inside Shadow DOM that querySelectorAll can't reach.

    Returns a list of dashboard dicts.
    """

    catalog_url = f"{oac_base_url}?pageid=catalog"
    _browse(f"goto {catalog_url}", timeout=TIMEOUT_NAV)
    _browse("wait --networkidle", timeout=TIMEOUT_NAV)
    time.sleep(5)

    # Verify we're on the catalog page and not redirected to login
    current_url = _browse("url")
    if "signin" in current_url.lower():
        raise ConnectionError(f"Catalog page redirected to login: {current_url}")

    dashboards = []

    # Wait for tree to render
    snap = _browse("snapshot", timeout=TIMEOUT_DEFAULT)
    tree_items = _parse_tree_items(snap)
    logger.info(f"Catalog tree items found: {len(tree_items)}")

    if not tree_items:
        time.sleep(5)
        snap = _browse("snapshot", timeout=TIMEOUT_DEFAULT)
        tree_items = _parse_tree_items(snap)
        logger.info(f"Catalog tree items after extra wait: {len(tree_items)}")

    # Expand: Shared Folders → Oracle → each cloud → each category.
    # Use _click_tree_item for unique nodes, _expand_all_matching for
    # categories that appear under multiple clouds (e.g., "Detail Dashboards"
    # exists under both Fusion ERP and Fusion HCM).
    snap = _click_tree_item("Shared Folders", snap)
    time.sleep(1)
    snap = _click_tree_item("Oracle", snap)

    for cloud in ["Fusion ERP", "Fusion HCM", "Fusion SCM"]:
        snap = _click_tree_item(cloud, snap)

    for folder in ["Detail Dashboard", "Overview Dashboard",
                    "Template Workbook", "Supply Chain"]:
        snap = _expand_all_matching(folder, snap)

    # Re-snapshot with everything expanded
    snap = _browse("snapshot", timeout=TIMEOUT_DEFAULT)
    all_items = _parse_tree_items(snap)
    logger.info(f"Tree items after expansion: {len(all_items)}")

    # Walk the tree to classify each leaf as a prebuilt dashboard.
    # Track current cloud and category by following the hierarchy.
    # Structure folders are identified by name; everything else is a leaf.
    CLOUD_MAP = {"Fusion ERP": "ERP", "Fusion HCM": "HCM", "Fusion SCM": "SCM"}
    CATEGORY_MAP = {
        "Detail Dashboards": "Detail Dashboard",
        "Overview Dashboards": "Overview Dashboard",
        "Template Workbooks": "Template Workbook",
        "Supply Chain Command Center": "Command Center",
    }
    STRUCTURAL = (
        {"My Folders", "Shared Folders", "Oracle"}
        | set(CLOUD_MAP.keys())
        | set(CATEGORY_MAP.keys())
    )

    current_cloud = ""
    current_category = ""
    for item in all_items:
        name = item["name"]
        if name in CLOUD_MAP:
            current_cloud = CLOUD_MAP[name]
            current_category = ""
        elif name in CATEGORY_MAP:
            current_category = CATEGORY_MAP[name]
        elif name in STRUCTURAL:
            continue
        elif current_cloud and current_category and not item["expanded"]:
            dashboards.append({
                "name": name,
                "cloud": current_cloud,
                "category": current_category,
                "dashboard_type": "prebuilt",
            })

    # Some category folders are "leaf folders" — they don't expand in the tree
    # but contain workbooks visible in the right-panel list view (e.g., Overview
    # Dashboards on some instances). Click each unexpanded category and scrape
    # the list view.
    leaf_categories = []
    current_cloud = ""
    for item in all_items:
        name = item["name"]
        if name in CLOUD_MAP:
            current_cloud = CLOUD_MAP[name]
        elif name in CATEGORY_MAP and not item["expanded"] and current_cloud:
            leaf_categories.append((item, current_cloud, CATEGORY_MAP[name]))

    for item, cloud, category in leaf_categories:
        _browse(f"click {item['ref']}")
        time.sleep(3)
        list_snap = _browse("snapshot", timeout=TIMEOUT_DEFAULT)
        list_items = _parse_list_view(list_snap)
        if list_items:
            logger.info(f"List view: {len(list_items)} items in {cloud}/{category}")
            for li in list_items:
                if li["item_type"] != "Folder":
                    dashboards.append({
                        "name": li["name"],
                        "cloud": cloud,
                        "category": category,
                        "dashboard_type": "prebuilt",
                    })

    logger.info(f"Prebuilt dashboards found: {len(dashboards)}")

    # Scrape custom content from Shared Folders root level
    snap = _click_tree_item("Shared Folders", snap)
    shared_text = _browse("text")
    custom_folders = []
    for name in ["CBRE Demo", "PUR-Initiative", "PUR-CCB", "Procurement_DV",
                  "Deloitte Analytics Object", "AI Assistant Demo Folder", "FDR V2 POC"]:
        if name in shared_text:
            custom_folders.append(name)

    # Get custom workbooks from home page
    _browse(f"goto {oac_base_url}?pageid=home", timeout=TIMEOUT_NAV)
    _browse("wait --networkidle", timeout=TIMEOUT_NAV)
    time.sleep(3)

    home_text = _browse("text")

    # Extract workbook names between "Toggle favorite" markers.
    # Then strip OAC UI chrome that gets captured (Favorites, View all, etc.)
    _UI_JUNK = re.compile(
        r'(Favorites|View all|Hidden|Small|Medium|Large|List|'
        r'\d+ Row[s]?|Done|Workbooks|Data Flows|Machine Learning|'
        r'Page \d+|Cancel|Dashboards and Reports|'
        r'Featured Watchlists|featuredWatchlists|'
        r'pagingControl|Page\d|content loaded).*$',
        re.IGNORECASE
    )
    workbook_names = re.findall(r'Toggle favorite([A-Z][^T]+?)(?=Toggle favorite|$)', home_text)
    for wb_name in workbook_names:
        wb_name = _UI_JUNK.sub('', wb_name).strip()
        if len(wb_name) > 3 and wb_name not in ("View all", "Actions"):
            dashboards.append({
                "name": wb_name,
                "cloud": "Custom",
                "category": "Workbook",
                "dashboard_type": "custom",
            })

    return dashboards


def _extract_canvas_tabs():
    """Extract canvas tab names from the current page."""
    return _browse_js("""
        (() => {
            const tabs = document.querySelectorAll('[role=tab]');
            let canvases = [];
            tabs.forEach(t => {
                const text = t.textContent.trim();
                if (text && text.length > 1 && text.length < 50 &&
                    !text.includes('Navigator') && !text.includes('Console'))
                    canvases.push(text);
            });
            return canvases.join('||');
        })()
    """)


def _extract_filters():
    """Extract filter names from the filter bar."""
    return _browse_js("""
        (() => {
            const filters = document.querySelectorAll(
                '[class*=filter] select, ' +
                '[class*=filter] [role=combobox], ' +
                '[class*=filter-bar] button'
            );
            let names = [];
            filters.forEach(f => {
                const text = f.textContent.trim() || f.getAttribute('title') || '';
                if (text && text.length > 2 && text.length < 50) names.push(text);
            });
            return names.join('||');
        })()
    """)


def _extract_viz_titles():
    """Extract visualization titles from the current canvas."""
    return _browse_js("""
        (() => {
            const headings = document.querySelectorAll(
                'h1, h2, h3, h4, ' +
                '[class*=viz-title], [class*=visualization] [class*=title]'
            );
            let titles = [];
            headings.forEach(h => {
                const text = h.textContent.trim();
                if (text && text.length > 3 && text.length < 80) titles.push(text);
            });
            return titles.join('||');
        })()
    """)


def _scrape_dashboard_detail(oac_base_url, dashboard_name, catalog_path):
    """Open a specific dashboard and extract canvases, visualizations, and filters.
    Returns a dict with detail information."""

    encoded_path = catalog_path.replace(" ", "%20").replace("/", "%2F")
    report_url = f"{oac_base_url}?pageid=visualAnalyzer&reportmode=full&reportpath={encoded_path}"

    _browse(f"goto {report_url}", timeout=TIMEOUT_DEEP)
    time.sleep(5)

    detail = {
        "direct_url": report_url,
        "canvases": [],
        "filters": [],
        "visualizations": [],
    }

    # Extract canvas tabs
    canvas_text = _extract_canvas_tabs()
    if canvas_text:
        detail["canvases"] = [c.strip() for c in canvas_text.split("||") if c.strip()]

    # Extract filters from the filter bar
    filter_text = _extract_filters()
    if filter_text:
        detail["filters"] = [f.strip() for f in filter_text.split("||") if f.strip()]

    # Fallback: parse filter names from page text
    if not detail["filters"]:
        page_text = _browse("text")
        filter_matches = re.findall(r'([A-Z][a-z]+(?: [A-Z][a-z]+)*)\s+All\b', page_text[:500])
        detail["filters"] = filter_matches[:10]

    # Extract visualization titles from the current canvas
    viz_text = _extract_viz_titles()
    if viz_text:
        detail["visualizations"] = [v.strip() for v in viz_text.split("||") if v.strip()]

    return detail


def _build_catalog_path(cloud, category, name):
    """Build the OAC catalog path for a dashboard."""
    cloud_folder = {"ERP": "Fusion ERP", "HCM": "Fusion HCM", "SCM": "Fusion SCM"}.get(cloud, "")
    cat_folder = {
        "Detail Dashboard": "Detail Dashboards",
        "Overview Dashboard": "Overview Dashboards",
        "Template Workbook": "Template Workbooks",
        "Command Center": "",
    }.get(category, "")

    if cloud_folder and cat_folder:
        return f"/@Catalog/shared/Oracle/{cloud_folder}/{cat_folder}/{name}"
    elif cloud_folder:
        return f"/@Catalog/shared/Oracle/{cloud_folder}/{name}"
    else:
        return f"/@Catalog/shared/{name}"


def _classify_subject_area(sa_name):
    """Classify a Subject Area into cloud and domain based on its naming convention.

    FDI Subject Areas follow the pattern: "Cloud - Domain"
    e.g., "Financials - AP Aging" → cloud="Financials", domain="AP Aging"
    """
    if " - " in sa_name:
        cloud, domain = sa_name.split(" - ", 1)
        return cloud.strip(), domain.strip()
    return sa_name.strip(), ""


def _scrape_subject_areas(oac_base_url):
    """Navigate to the Data tab, filter by Subject Area type, and extract all SAs.

    Subject Areas are the core of FDI's Semantic Model — prepackaged business
    domains containing Logical Star Schemas (Fact + Dimension tables).

    Returns a list of dicts with: name, cloud, domain
    """
    # Navigate to home page
    _browse(f"goto {oac_base_url}?pageid=home", timeout=TIMEOUT_NAV)
    _browse("wait --networkidle", timeout=TIMEOUT_NAV)
    time.sleep(3)

    # Click "Data" filter tab
    _browse_js("""
        const filters = document.querySelectorAll('.bitech-artifact-filter');
        for (const f of filters) {
            if (f.textContent.trim() === 'Data') { f.click(); break; }
        }
    """)
    time.sleep(2)

    # Click "Subject Area" in the type filter dropdown
    _browse_js("""
        const items = document.querySelectorAll('.bi-quicksearchmenu-item');
        for (const item of items) {
            if (item.textContent.trim() === 'Subject Area') {
                item.click();
                break;
            }
        }
    """)
    time.sleep(3)

    # Extract all Subject Area names from the filtered results
    sa_text = _browse_js("""
        (() => {
            const names = document.querySelectorAll('.bitech-artifact-name');
            let items = [];
            names.forEach(n => {
                const text = n.textContent.trim();
                if (text && text.length > 1) items.push(text);
            });
            return items.join('||');
        })()
    """)

    subject_areas = []
    seen = set()
    if sa_text:
        for sa_name in sa_text.split("||"):
            sa_name = sa_name.strip()
            if sa_name and sa_name not in seen:
                seen.add(sa_name)
                cloud, domain = _classify_subject_area(sa_name)
                subject_areas.append({
                    "name": sa_name,
                    "cloud": cloud,
                    "domain": domain,
                })

    logger.info(f"Found {len(subject_areas)} Subject Areas")
    return subject_areas


def _scrape_datasets(oac_base_url):
    """Navigate to the Data tab, filter by Dataset type, and extract all datasets.

    Datasets are custom data objects (uploaded spreadsheets, DB connections, etc.)
    that workbooks use alongside Subject Areas.

    Returns a list of dicts with: name, owner
    """
    _browse(f"goto {oac_base_url}?pageid=home", timeout=TIMEOUT_NAV)
    _browse("wait --networkidle", timeout=TIMEOUT_NAV)
    time.sleep(3)

    # Click "Data" filter
    _browse_js("""
        const filters = document.querySelectorAll('.bitech-artifact-filter');
        for (const f of filters) {
            if (f.textContent.trim() === 'Data') { f.click(); break; }
        }
    """)
    time.sleep(2)

    # Click "Dataset" in the type filter
    _browse_js("""
        const items = document.querySelectorAll('.bi-quicksearchmenu-item');
        for (const item of items) {
            if (item.textContent.trim() === 'Dataset') {
                item.click();
                break;
            }
        }
    """)
    time.sleep(3)

    # Extract dataset names and owners from the artifact grid
    ds_text = _browse_js("""
        (() => {
            const artifacts = document.querySelectorAll('.bitech-artifact-grid-view, [class*=bitech-artifact]');
            let items = [];
            let seen = new Set();
            artifacts.forEach(a => {
                const nameEl = a.querySelector('.bitech-artifact-name');
                const ownerEl = a.querySelector('.bitech-artifact-owner, [class*=owner]');
                if (nameEl) {
                    const name = nameEl.textContent.trim();
                    const owner = ownerEl ? ownerEl.textContent.trim() : '';
                    if (name.length > 1 && !seen.has(name)) {
                        seen.add(name);
                        items.push(name + '||' + owner);
                    }
                }
            });
            return items.join('\\n');
        })()
    """)

    datasets = []
    if ds_text:
        for line in ds_text.splitlines():
            parts = line.split("||", 1)
            name = parts[0].strip()
            owner = parts[1].strip() if len(parts) > 1 else ""
            if name:
                datasets.append({"name": name, "owner": owner})

    logger.info(f"Found {len(datasets)} Datasets")
    return datasets


def _scrape_shared_folders(oac_base_url):
    """Navigate to the catalog and extract Shared Folders structure.

    Returns a list of dicts with: name, owner, modified_date
    """
    _browse(f"goto {oac_base_url}?pageid=catalog", timeout=TIMEOUT_NAV)
    _browse("wait --networkidle", timeout=TIMEOUT_NAV)
    time.sleep(3)

    # Click Shared Folders in the tree
    _browse_js("""
        const items = document.querySelectorAll('[role=treeitem]');
        for (const item of items) {
            if (item.textContent.includes('Shared Folders')) {
                const span = item.querySelector('span') || item;
                span.click();
                break;
            }
        }
    """)
    time.sleep(3)

    # Extract folder list from the page text (catalog list view)
    page_text = _browse("text")

    # Parse folder names from the catalog text.
    # The text contains: "FoldersMy Folders..." then folder entries like:
    # "CBRE DemoSystem AccountFeb 27, 2026"
    # We need a more reliable extraction — use the tree items
    folder_text = _browse_js("""
        (() => {
            const items = document.querySelectorAll('[role=treeitem]');
            let folders = [];
            let inShared = false;
            for (const item of items) {
                const text = item.textContent.trim();
                if (text.includes('Shared Folders')) {
                    inShared = true;
                    continue;
                }
                if (inShared && text.length > 1 && text.length < 100) {
                    const spans = item.querySelectorAll('span');
                    let name = '';
                    if (spans.length > 0) {
                        for (const s of spans) {
                            const t = s.textContent.trim();
                            if (t.length > 1) name = t;
                        }
                    }
                    if (!name) name = text.split('\\n')[0].trim();
                    if (name && name !== 'My Folders') folders.push(name);
                }
            }
            return folders.join('||');
        })()
    """)

    folders = []
    seen = set()
    if folder_text:
        for name in folder_text.split("||"):
            name = name.strip()
            if name and name not in seen:
                seen.add(name)
                folders.append({"name": name, "owner": "", "modified_date": ""})

    # If tree didn't work, parse from page text (fallback)
    if not folders:
        # Known shared folder names from the catalog text
        for line in page_text.split("Toggle favorite"):
            line = line.strip()
            if line and len(line) < 80:
                # Extract name (first part before owner email)
                parts = re.split(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}|System Account', line)
                name = parts[0].strip() if parts else ""
                if name and len(name) > 1 and name not in seen:
                    seen.add(name)
                    folders.append({"name": name, "owner": "", "modified_date": ""})

    logger.info(f"Found {len(folders)} Shared Folders")
    return folders


def scrape_oac_dashboards(instance_url=None, username=None, password=None,
                           deep_scrape=False, progress_callback=None):
    """Main entry point: discover and catalog all OAC content.

    Scrapes the FDI instance's full data architecture:
    - Subject Areas (Semantic Model layer)
    - Datasets (custom data objects)
    - Shared Folders (catalog organization)
    - Workbooks/Dashboards (visualization layer)

    Args:
        instance_url: FDI/OAC instance URL (reads from .env if not provided)
        username: Login username (reads from .env if not provided)
        password: Login password (reads from .env if not provided)
        deep_scrape: If True, open each dashboard to extract canvases/filters/visualizations
        progress_callback: callable(current, total, message) for progress reporting

    Returns:
        dict with: success, dashboards_found, details, error
    """
    # Prefer the credentials module (keyring > .env > OS env). Fall back to
    # the inline .env reader if the package isn't importable (headless scripts).
    try:
        from credentials import load as _load_creds
        _c = _load_creds()
        instance_url = instance_url or _c.instance_url
        username = username or _c.username
        password = password or _c.password
    except Exception:
        env = _load_env()
        instance_url = instance_url or env.get("FDI_INSTANCE_URL", "")
        username = username or env.get("FDI_USERNAME", "")
        password = password or env.get("FDI_PASSWORD", "")

    if not all([instance_url, username, password]):
        return {"success": False, "error": "Missing credentials. Configure FDI credentials via the app sidebar, or set FDI_INSTANCE_URL, FDI_USERNAME, FDI_PASSWORD in .env"}

    result = {
        "success": True,
        "instance_url": instance_url,
        "dashboards_found": 0,
        "subject_areas_found": 0,
        "datasets_found": 0,
        "folders_found": 0,
        "deep_scraped": 0,
        "scrape_date": datetime.now().isoformat(),
        "error": None,
    }

    try:
        _check_browse_binary()
        if progress_callback:
            progress_callback(0, 100, "Authenticating...")

        # Start the browse daemon
        _browse("status")
        time.sleep(1)

        # Authenticate
        oac_base_url = _authenticate(instance_url, username, password)
        if progress_callback:
            progress_callback(5, 100, "Authenticated. Discovering catalog...")

        # Scrape the catalog tree
        dashboards = _scrape_catalog_tree(oac_base_url)
        result["dashboards_found"] = len(dashboards)

        if progress_callback:
            progress_callback(20, 100, f"Found {len(dashboards)} dashboards. Storing...")

        # Store in database
        conn = get_db()
        now = datetime.now().isoformat()

        for db in dashboards:
            db_id = _generate_id(instance_url, db["name"], db["cloud"], db["category"])
            catalog_path = _build_catalog_path(db["cloud"], db["category"], db["name"])

            conn.execute(
                """INSERT OR REPLACE INTO oac_dashboards
                   (dashboard_id, instance_url, name, path, dashboard_type,
                    cloud, category, owner, modified_date, direct_url, last_scraped)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (db_id, instance_url, db["name"], catalog_path, db["dashboard_type"],
                 db["cloud"], db["category"], db.get("owner", ""),
                 db.get("modified_date", ""), "", now)
            )
        conn.commit()

        # ── Scrape Subject Areas (Semantic Model layer) ──
        if progress_callback:
            progress_callback(25, 100, "Discovering Subject Areas...")

        try:
            subject_areas = _scrape_subject_areas(oac_base_url)
            result["subject_areas_found"] = len(subject_areas)

            for sa in subject_areas:
                sa_id = _generate_id(instance_url, "sa", sa["name"])
                fa = get_functional_area_for_sa(sa["name"])
                sa_type = "platform" if sa["name"] in PLATFORM_SUBJECT_AREAS else (
                    "ootb" if fa else "custom"
                )
                conn.execute(
                    """INSERT OR REPLACE INTO oac_subject_areas
                       (subject_area_id, instance_url, name, cloud, domain,
                        functional_area, sa_type, last_scraped)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (sa_id, instance_url, sa["name"], sa["cloud"], sa["domain"],
                     fa or "", sa_type, now)
                )
            conn.commit()
        except Exception as e:
            logger.warning(f"Subject Area scrape failed: {e}")

        # ── Scrape Datasets (custom data objects) ──
        if progress_callback:
            progress_callback(35, 100, "Discovering Datasets...")

        try:
            datasets = _scrape_datasets(oac_base_url)
            result["datasets_found"] = len(datasets)

            for ds in datasets:
                ds_id = _generate_id(instance_url, "ds", ds["name"])
                conn.execute(
                    """INSERT OR REPLACE INTO oac_datasets
                       (dataset_id, instance_url, name, owner, last_scraped)
                       VALUES (?, ?, ?, ?, ?)""",
                    (ds_id, instance_url, ds["name"], ds["owner"], now)
                )
            conn.commit()
        except Exception as e:
            logger.warning(f"Dataset scrape failed: {e}")

        # ── Scrape Shared Folders (catalog structure) ──
        if progress_callback:
            progress_callback(45, 100, "Discovering Shared Folders...")

        try:
            folders = _scrape_shared_folders(oac_base_url)
            result["folders_found"] = len(folders)

            for folder in folders:
                f_id = _generate_id(instance_url, "folder", folder["name"])
                conn.execute(
                    """INSERT OR REPLACE INTO oac_folders
                       (folder_id, instance_url, name, parent_path, owner, modified_date, last_scraped)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (f_id, instance_url, folder["name"], "/Shared Folders",
                     folder["owner"], folder["modified_date"], now)
                )
            conn.commit()
        except Exception as e:
            logger.warning(f"Shared Folders scrape failed: {e}")

        # Deep scrape if requested
        if deep_scrape:
            total = len(dashboards)
            scraped = 0

            for i, db in enumerate(dashboards):
                if progress_callback:
                    pct = 20 + int(80 * i / max(total, 1))
                    progress_callback(pct, 100, f"Deep scraping {db['name'][:40]}... ({i+1}/{total})")

                try:
                    catalog_path = _build_catalog_path(db["cloud"], db["category"], db["name"])
                    detail = _scrape_dashboard_detail(oac_base_url, db["name"], catalog_path)

                    db_id = _generate_id(instance_url, db["name"], db["cloud"], db["category"])

                    # Update direct URL
                    conn.execute(
                        "UPDATE oac_dashboards SET direct_url = ? WHERE dashboard_id = ?",
                        (detail["direct_url"], db_id)
                    )

                    # Store canvases
                    for j, canvas_name in enumerate(detail["canvases"]):
                        canvas_id = _generate_id(db_id, canvas_name, j)
                        conn.execute(
                            "INSERT OR REPLACE INTO oac_canvases (canvas_id, dashboard_id, name, position) VALUES (?, ?, ?, ?)",
                            (canvas_id, db_id, canvas_name, j)
                        )

                        # Store visualizations for this canvas
                        for viz_name in detail["visualizations"]:
                            viz_id = _generate_id(canvas_id, viz_name)
                            conn.execute(
                                "INSERT OR REPLACE INTO oac_visualizations (viz_id, canvas_id, name, viz_type) VALUES (?, ?, ?, ?)",
                                (viz_id, canvas_id, viz_name, "")
                            )

                    # Store filters
                    for filter_name in detail["filters"]:
                        filter_id = _generate_id(db_id, filter_name)
                        conn.execute(
                            "INSERT OR REPLACE INTO oac_filters (filter_id, dashboard_id, name) VALUES (?, ?, ?)",
                            (filter_id, db_id, filter_name)
                        )

                    conn.commit()
                    scraped += 1
                    time.sleep(1)  # Pace between dashboards

                except Exception as e:
                    logger.warning(f"Failed to deep scrape {db['name']}: {e}")
                    continue

            result["deep_scraped"] = scraped

        conn.close()

        if progress_callback:
            progress_callback(100, 100,
                f"Done. {result['dashboards_found']} workbooks, "
                f"{result['subject_areas_found']} subject areas, "
                f"{result['datasets_found']} datasets, "
                f"{result['folders_found']} folders.")

    except Exception as e:
        result["success"] = False
        result["error"] = str(e)
        logger.error(f"OAC scrape failed: {e}")

    finally:
        try:
            _browse("stop")
        except Exception:
            pass

    return result


def get_dashboard_catalog(instance_url=None):
    """Get the stored dashboard catalog from the database."""
    conn = get_db()
    query = "SELECT * FROM oac_dashboards"
    params = []
    if instance_url:
        query += " WHERE instance_url = ?"
        params = [instance_url]
    query += " ORDER BY cloud, category, name"

    import pandas as pd
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def get_dashboard_detail(dashboard_id):
    """Get full detail for a specific dashboard including canvases, visualizations, filters."""
    conn = get_db()

    dashboard = conn.execute(
        "SELECT * FROM oac_dashboards WHERE dashboard_id = ?", (dashboard_id,)
    ).fetchone()

    canvases = conn.execute(
        "SELECT * FROM oac_canvases WHERE dashboard_id = ? ORDER BY position", (dashboard_id,)
    ).fetchall()

    filters = conn.execute(
        "SELECT * FROM oac_filters WHERE dashboard_id = ?", (dashboard_id,)
    ).fetchall()

    vizs = []
    for canvas in canvases:
        canvas_vizs = conn.execute(
            "SELECT * FROM oac_visualizations WHERE canvas_id = ?", (canvas["canvas_id"],)
        ).fetchall()
        vizs.extend(canvas_vizs)

    conn.close()

    return {
        "dashboard": dict(dashboard) if dashboard else None,
        "canvases": [dict(c) for c in canvases],
        "filters": [dict(f) for f in filters],
        "visualizations": [dict(v) for v in vizs],
    }


def search_dashboards(query_text):
    """Search dashboards by name, cloud, or category."""
    conn = get_db()
    import pandas as pd
    df = pd.read_sql_query(
        "SELECT * FROM oac_dashboards WHERE name LIKE ? OR cloud LIKE ? OR category LIKE ?",
        conn, params=[f"%{query_text}%"] * 3
    )
    conn.close()
    return df


def get_subject_areas(instance_url=None):
    """Get all Subject Areas from the database, grouped by cloud."""
    conn = get_db()
    import pandas as pd
    query = "SELECT * FROM oac_subject_areas"
    params = []
    if instance_url:
        query += " WHERE instance_url = ?"
        params = [instance_url]
    query += " ORDER BY cloud, domain"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def get_datasets(instance_url=None):
    """Get all Datasets from the database."""
    conn = get_db()
    import pandas as pd
    query = "SELECT * FROM oac_datasets"
    params = []
    if instance_url:
        query += " WHERE instance_url = ?"
        params = [instance_url]
    query += " ORDER BY name"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def get_shared_folders(instance_url=None):
    """Get all Shared Folders from the database."""
    conn = get_db()
    import pandas as pd
    query = "SELECT * FROM oac_folders"
    params = []
    if instance_url:
        query += " WHERE instance_url = ?"
        params = [instance_url]
    query += " ORDER BY name"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def get_instance_summary(instance_url=None):
    """Get a complete summary of the FDI instance's OAC content."""
    conn = get_db()
    import pandas as pd

    where = " WHERE instance_url = ?" if instance_url else ""
    params = [instance_url] if instance_url else []

    dashboards = pd.read_sql_query(f"SELECT COUNT(*) as cnt FROM oac_dashboards{where}", conn, params=params).iloc[0]["cnt"]
    subject_areas = pd.read_sql_query(f"SELECT COUNT(*) as cnt FROM oac_subject_areas{where}", conn, params=params).iloc[0]["cnt"]
    datasets = pd.read_sql_query(f"SELECT COUNT(*) as cnt FROM oac_datasets{where}", conn, params=params).iloc[0]["cnt"]
    folders = pd.read_sql_query(f"SELECT COUNT(*) as cnt FROM oac_folders{where}", conn, params=params).iloc[0]["cnt"]

    # Subject Areas by cloud
    sa_by_cloud = pd.read_sql_query(
        f"SELECT cloud, COUNT(*) as count FROM oac_subject_areas{where} GROUP BY cloud ORDER BY count DESC",
        conn, params=params
    )

    conn.close()

    return {
        "workbooks": dashboards,
        "subject_areas": subject_areas,
        "datasets": datasets,
        "folders": folders,
        "sa_by_cloud": sa_by_cloud.to_dict("records") if not sa_by_cloud.empty else [],
    }
