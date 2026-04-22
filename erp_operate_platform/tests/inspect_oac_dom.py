"""
Interactive OAC DOM inspection — authenticates, then explores:
1. A workbook page (canvases, viz, data panel)
2. The catalog tree (subject areas, folders)
3. The home page (data panel, datasets)

Captures screenshots and detailed DOM snapshots at each step.
"""
import subprocess, shlex, time, tempfile, json, sys
from pathlib import Path

BROWSE = str(Path.home() / ".claude" / "skills" / "gstack" / "browse" / "dist" / "browse.exe")
SHOTS = Path(tempfile.gettempdir()) / "oac_inspect"
SHOTS.mkdir(exist_ok=True)

# Load credentials from .env
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
_ENV = {}
if _ENV_PATH.exists():
    for _line in _ENV_PATH.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if "=" in _line and not _line.startswith("#"):
            _k, _v = _line.split("=", 1)
            _ENV[_k.strip()] = _v.strip()
FDI_URL = _ENV.get("FDI_INSTANCE_URL", "")
FDI_USER = _ENV.get("FDI_USERNAME", "")
FDI_PASS = _ENV.get("FDI_PASSWORD", "")
if not all([FDI_URL, FDI_USER, FDI_PASS]):
    print("ERROR: Set FDI_INSTANCE_URL, FDI_USERNAME, FDI_PASSWORD in .env")
    sys.exit(1)

def run(cmd, timeout=60):
    args = [BROWSE] + shlex.split(cmd)
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    return r.stdout.strip(), r.stderr.strip()

def js(code, timeout=30):
    tmp = Path(tempfile.gettempdir()) / "oac_inspect_js.js"
    tmp.write_text(code, encoding="utf-8")
    r = subprocess.run([BROWSE, "eval", str(tmp)], capture_output=True, text=True,
                       timeout=timeout, encoding="utf-8", errors="replace")
    return r.stdout.strip()

def shot(name):
    run(f"screenshot {SHOTS}/{name}.png")
    print(f"  [screenshot] {SHOTS}/{name}.png")

def section(title):
    print(f"\n{'='*60}\n{title}\n{'='*60}")

# ── Auth ──
section("AUTHENTICATING")
run(f"goto {FDI_URL}/ui/oax", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(2)

snap, _ = run("snapshot")
# Find and fill login form
import re
def find_ref(snap_text, role, label):
    for line in snap_text.splitlines():
        if f"[{role}]" in line and label.lower() in line.lower():
            m = re.match(r"(@e\d+)", line.strip())
            if m: return m.group(1)
    return None

user_ref = find_ref(snap, "textbox", "User Name")
pass_ref = find_ref(snap, "textbox", "Password")
if user_ref and pass_ref:
    run(f'fill {user_ref} "{FDI_USER}"')
    run(f'fill {pass_ref} "{FDI_PASS}"')
    snap, _ = run("snapshot")
    sign_ref = find_ref(snap, "button", "Sign In")
    if sign_ref:
        run(f"click {sign_ref}")
        run("wait --networkidle", timeout=60)
        time.sleep(5)
        print("Auth: signed in")

url, _ = run("url")
print(f"URL: {url}")

# Find OAC URL from FDI page
oac_url = ""
for attempt in range(4):
    links, _ = run("links")
    for line in links.splitlines():
        if "analytics" in line and "Home Page" in line:
            for sep in ["\u2192", "->"]:
                if sep in line:
                    oac_url = line.split(sep, 1)[1].strip()
                    break
        if oac_url: break
    if oac_url: break
    time.sleep(5)

print(f"OAC URL: {oac_url}")

# Navigate to OAC
run(f"goto {oac_url}", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)

# Re-auth if needed
cur, _ = run("url")
if "signin" in cur.lower():
    print("SSO re-auth needed for OAC domain")
    snap, _ = run("snapshot")
    u = find_ref(snap, "textbox", "User Name")
    p = find_ref(snap, "textbox", "Password")
    if u and p:
        run(f'fill {u} "{FDI_USER}"')
        run(f'fill {p} "{FDI_PASS}"')
        snap, _ = run("snapshot")
        s = find_ref(snap, "button", "Sign In")
        if s:
            run(f"click {s}")
            run("wait --networkidle", timeout=60)
            time.sleep(5)

cur, _ = run("url")
print(f"Now at: {cur}")
shot("00_oac_home")

# ══════════════════════════════════════════════════════════════
# PART 1: INSPECT OAC HOME PAGE
# ══════════════════════════════════════════════════════════════
section("PART 1: OAC HOME PAGE")

text, _ = run("text")
print(f"Home page text (first 1000):\n{text[:1000]}")

snap, _ = run("snapshot")
print(f"\nHome snapshot ({len(snap.splitlines())} elements):")
for line in snap.splitlines()[:50]:
    print(f"  {line.strip()}")

# ══════════════════════════════════════════════════════════════
# PART 2: OPEN A WORKBOOK — Revenue Analysis
# ══════════════════════════════════════════════════════════════
section("PART 2: WORKBOOK — Revenue Analysis")

# Click on Revenue Analysis workbook from home
print("Searching for Revenue Analysis link...")
snap, _ = run("snapshot")
wb_ref = None
for line in snap.splitlines():
    if "Revenue Analysis" in line and ("link" in line or "button" in line or "img" in line):
        m = re.match(r"(@e\d+)", line.strip())
        if m:
            wb_ref = m.group(1)
            print(f"  Found: {line.strip()}")
            break

if not wb_ref:
    # Try finding via text and clicking
    print("  Not found in snapshot. Trying JS click...")
    js("""
        const items = document.querySelectorAll('a, [role=link], [role=button]');
        for (const item of items) {
            if (item.textContent.includes('Revenue Analysis')) {
                item.click();
                break;
            }
        }
    """)
else:
    run(f"click {wb_ref}")

time.sleep(8)
run("wait --networkidle", timeout=60)
time.sleep(3)

cur, _ = run("url")
print(f"Workbook URL: {cur}")
shot("01_workbook_page")

# Full snapshot of workbook
snap, _ = run("snapshot")
print(f"\nWorkbook snapshot ({len(snap.splitlines())} elements):")
for line in snap.splitlines()[:80]:
    print(f"  {line.strip()}")
if len(snap.splitlines()) > 80:
    print(f"  ... ({len(snap.splitlines())-80} more)")

# Text content
text, _ = run("text")
print(f"\nWorkbook text (first 1500):\n{text[:1500]}")

# Deep DOM inspection: roles, data attributes, class patterns
print("\n--- DOM STRUCTURE ---")
dom_info = js("""
    function inspect() {
        let r = '';

        // Tabs (canvases)
        const tabs = document.querySelectorAll('[role=tab], [role=tablist] > *');
        r += 'TABS: ' + tabs.length + '\\n';
        tabs.forEach((t,i) => { if(i<15) r += '  ' + t.tagName + ' | ' + t.getAttribute('role') + ' | ' + t.textContent.trim().substring(0,60) + '\\n'; });

        // Data panel / columns / measures
        const panels = document.querySelectorAll('[class*=data-panel], [class*=datapanel], [class*=subject], [class*=measure], [class*=dimension], [class*=column-list]');
        r += '\\nDATA PANELS: ' + panels.length + '\\n';
        panels.forEach((p,i) => { if(i<10) r += '  ' + p.tagName + '.' + p.className.substring(0,80) + '\\n'; });

        // Tree items (subject area trees, dimension hierarchies)
        const trees = document.querySelectorAll('[role=tree], [role=treeitem], [role=group]');
        r += '\\nTREE ITEMS: ' + trees.length + '\\n';
        trees.forEach((t,i) => { if(i<20) r += '  ' + t.tagName + ' [' + t.getAttribute('role') + '] ' + t.textContent.trim().substring(0,60) + '\\n'; });

        // Headings / titles
        const heads = document.querySelectorAll('h1, h2, h3, h4, h5, [class*=title], [class*=Title]');
        r += '\\nHEADINGS/TITLES: ' + heads.length + '\\n';
        heads.forEach((h,i) => { if(i<20) r += '  ' + h.tagName + '.' + (h.className||'').substring(0,40) + ' = ' + h.textContent.trim().substring(0,60) + '\\n'; });

        // Visualization containers
        const vizs = document.querySelectorAll('[class*=viz], [class*=visual], [class*=chart], [class*=graph], [class*=table-view]');
        r += '\\nVIZ CONTAINERS: ' + vizs.length + '\\n';
        vizs.forEach((v,i) => { if(i<15) r += '  ' + v.tagName + '.' + v.className.substring(0,80) + '\\n'; });

        // Filter bars
        const filters = document.querySelectorAll('[class*=filter], [class*=prompt], [class*=parameter]');
        r += '\\nFILTERS: ' + filters.length + '\\n';
        filters.forEach((f,i) => { if(i<10) r += '  ' + f.tagName + '.' + f.className.substring(0,80) + ' = ' + f.textContent.trim().substring(0,60) + '\\n'; });

        // All ARIA landmarks
        const landmarks = document.querySelectorAll('[role=main], [role=navigation], [role=complementary], [role=toolbar], [role=menubar]');
        r += '\\nARIA LANDMARKS: ' + landmarks.length + '\\n';
        landmarks.forEach((l,i) => r += '  ' + l.tagName + ' [' + l.getAttribute('role') + '] ' + (l.className||'').substring(0,60) + '\\n');

        return r;
    }
    inspect();
""")
print(dom_info)

# ══════════════════════════════════════════════════════════════
# PART 3: CHECK THE DATA PANEL (Subject Areas, Columns)
# ══════════════════════════════════════════════════════════════
section("PART 3: DATA PANEL INSPECTION")

# Look for a "Data" panel toggle or data elements panel
data_info = js("""
    // Check for data panel elements — OAC typically has a left panel
    // with Subject Areas, columns (measures/dimensions)
    const allElements = document.querySelectorAll('*');
    let dataRelated = [];
    for (const el of allElements) {
        const cls = (el.className || '').toString().toLowerCase();
        const text = el.textContent.trim().substring(0, 80);
        if ((cls.includes('data') || cls.includes('subject') || cls.includes('column') ||
             cls.includes('measure') || cls.includes('dimension') || cls.includes('dataset') ||
             cls.includes('semantic') || cls.includes('fact') || cls.includes('hierarchy')) &&
            !cls.includes('svg') && text.length > 0 && text.length < 200) {
            dataRelated.push(el.tagName + '.' + cls.substring(0, 60) + ' => ' + text.substring(0, 80));
        }
    }
    // Deduplicate and limit
    let unique = [...new Set(dataRelated)];
    'Data-related elements: ' + unique.length + '\\n' + unique.slice(0, 40).join('\\n');
""")
print(data_info)

# ══════════════════════════════════════════════════════════════
# PART 4: CATALOG — SHARED FOLDERS TREE
# ══════════════════════════════════════════════════════════════
section("PART 4: CATALOG TREE")

run(f"goto {oac_url}?pageid=catalog", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)

snap, _ = run("snapshot")
print(f"Catalog snapshot ({len(snap.splitlines())} elements):")
for line in snap.splitlines()[:50]:
    print(f"  {line.strip()}")

shot("02_catalog")

# Click Shared Folders and explore
js("""
    const items = document.querySelectorAll('[role=treeitem]');
    if (items.length > 1) items[1].click();
""")
time.sleep(2)

# Expand to see all top-level shared folders
snap, _ = run("snapshot")
tree_info = js("""
    const items = document.querySelectorAll('[role=treeitem]');
    let r = 'Tree items: ' + items.length + '\\n';
    items.forEach((item, i) => {
        const text = item.textContent.trim().substring(0, 80);
        const expanded = item.getAttribute('aria-expanded');
        const level = item.getAttribute('aria-level') || '?';
        r += '  L' + level + ' [' + (expanded || 'leaf') + '] ' + text + '\\n';
    });
    r;
""")
print(tree_info)
shot("03_shared_folders")

print(f"\nDone. All screenshots in: {SHOTS}")
