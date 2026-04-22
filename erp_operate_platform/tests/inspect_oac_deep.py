"""
Deep OAC DOM inspection — Part 2
Assumes browser is already authenticated from inspect_oac_dom.py.
Explores: Data tab (Subject Areas), Workbook interior, Shared Folders contents.
"""
import subprocess, shlex, time, tempfile, re, sys
from pathlib import Path

BROWSE = str(Path.home() / ".claude" / "skills" / "gstack" / "browse" / "dist" / "browse.exe")
SHOTS = Path(tempfile.gettempdir()) / "oac_inspect"
SHOTS.mkdir(exist_ok=True)

# Load OAC URL from .env
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
_ENV = {}
if _ENV_PATH.exists():
    for _line in _ENV_PATH.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if "=" in _line and not _line.startswith("#"):
            _k, _v = _line.split("=", 1)
            _ENV[_k.strip()] = _v.strip()
OAC = _ENV.get("OAC_URL", "")
if not OAC:
    print("ERROR: Set OAC_URL in .env")
    sys.exit(1)

def run(cmd, timeout=60):
    args = [BROWSE] + shlex.split(cmd)
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    return r.stdout.strip(), r.stderr.strip()

def js(code, timeout=30):
    tmp = Path(tempfile.gettempdir()) / "oac_deep_js.js"
    tmp.write_text(code, encoding="utf-8")
    r = subprocess.run([BROWSE, "eval", str(tmp)], capture_output=True, text=True,
                       timeout=timeout, encoding="utf-8", errors="replace")
    return r.stdout.strip()

def shot(name):
    run(f"screenshot {SHOTS}/{name}.png")
    print(f"  [screenshot] {SHOTS}/{name}.png")

def section(title):
    print(f"\n{'='*60}\n{title}\n{'='*60}")

# ══════════════════════════════════════════════════════════════
# PART A: Click "Data" filter on Home Page — see Subject Areas
# ══════════════════════════════════════════════════════════════
section("PART A: DATA TAB — Subject Areas & Datasets")

# Navigate to home
run(f"goto {OAC}?pageid=home", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)

# Click the "Data" filter chip
print("Clicking 'Data' filter...")
result = js("""
    const filters = document.querySelectorAll('.bitech-artifact-filter');
    let clicked = false;
    for (const f of filters) {
        if (f.textContent.trim() === 'Data') {
            f.click();
            clicked = true;
            break;
        }
    }
    clicked ? 'clicked' : 'not found';
""")
print(f"  Result: {result}")
time.sleep(3)
shot("10_data_tab")

# Get the data view content
text, _ = run("text")
print(f"\nData tab text (first 2000):\n{text[:2000]}")

# Extract artifact names visible under "Data"
data_items = js("""
    const names = document.querySelectorAll('.bitech-artifact-name');
    let items = [];
    names.forEach(n => {
        const text = n.textContent.trim();
        if (text && text.length > 1) items.push(text);
    });
    'Items: ' + items.length + '\\n' + items.join('\\n');
""")
print(f"\nData artifacts:\n{data_items}")

# Check for subject area items specifically
sa_items = js("""
    // Look for anything labeled as subject area
    const all = document.querySelectorAll('*');
    let sa = [];
    for (const el of all) {
        const cls = (el.className || '').toString().toLowerCase();
        const text = el.textContent.trim();
        if ((cls.includes('subject') || text.includes('Subject Area')) && text.length < 200) {
            sa.push(el.tagName + '.' + cls.substring(0,50) + ' => ' + text.substring(0,80));
        }
    }
    'Subject Area elements: ' + sa.length + '\\n' + [...new Set(sa)].slice(0,20).join('\\n');
""")
print(f"\n{sa_items}")

# ══════════════════════════════════════════════════════════════
# PART B: Navigate to the "Subject Area" creation page to list SAs
# ══════════════════════════════════════════════════════════════
section("PART B: SUBJECT AREAS LIST")

# The OAC has a pageid=subjectareas or similar — let's try
sa_url = f"{OAC}?pageid=modeler&subpageid=semantic"
print(f"Trying Subject Areas page: {sa_url}")
run(f"goto {sa_url}", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)
cur, _ = run("url")
print(f"Landed on: {cur}")

text, _ = run("text")
print(f"Text (first 1500):\n{text[:1500]}")
shot("11_subject_areas_page")

# ══════════════════════════════════════════════════════════════
# PART C: OPEN A WORKBOOK by double-click
# ══════════════════════════════════════════════════════════════
section("PART C: OPEN WORKBOOK VIA DOUBLE-CLICK")

# Navigate back to home
run(f"goto {OAC}?pageid=home", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)

# Double-click "Revenue Analysis" card
print("Double-clicking Revenue Analysis...")
result = js("""
    const names = document.querySelectorAll('.bitech-artifact-name');
    let target = null;
    for (const n of names) {
        if (n.textContent.trim() === 'Revenue Analysis') {
            target = n.closest('.bitech-artifact-grid-view') || n.parentElement;
            break;
        }
    }
    if (target) {
        const event = new MouseEvent('dblclick', { bubbles: true, cancelable: true });
        target.dispatchEvent(event);
        'double-clicked';
    } else {
        'not found';
    }
""")
print(f"  Result: {result}")
time.sleep(10)
run("wait --networkidle", timeout=60)
time.sleep(3)

cur, _ = run("url")
print(f"URL after open: {cur}")
shot("12_workbook_open")

# Check if we're inside a workbook now
snap, _ = run("snapshot")
print(f"\nWorkbook snapshot ({len(snap.splitlines())} elements):")
for line in snap.splitlines()[:60]:
    print(f"  {line.strip()}")

text, _ = run("text")
print(f"\nWorkbook text (first 2000):\n{text[:2000]}")

# Deep DOM inspection inside the workbook
wb_dom = js("""
    function inspectWorkbook() {
        let r = '';

        // Canvas tabs
        const tabs = document.querySelectorAll('[role=tab]');
        r += 'TABS: ' + tabs.length + '\\n';
        tabs.forEach((t,i) => { if(i<20) r += '  ' + t.textContent.trim().substring(0,60) + '\\n'; });

        // OAC canvas tabs (specific classes)
        const canvasTabs = document.querySelectorAll('[class*=canvas-tab], [class*=tab-bar] [class*=tab], .bics-workbook-tab');
        r += '\\nCANVAS TABS (class): ' + canvasTabs.length + '\\n';
        canvasTabs.forEach((t,i) => { if(i<10) r += '  ' + t.tagName + '.' + (t.className||'').substring(0,60) + ' = ' + t.textContent.trim().substring(0,40) + '\\n'; });

        // Data panel — subject areas, columns
        const dataPanelItems = document.querySelectorAll('[class*=data-elements], [class*=subject-area], [class*=data-panel], [class*=elements-panel]');
        r += '\\nDATA PANEL: ' + dataPanelItems.length + '\\n';
        dataPanelItems.forEach((d,i) => { if(i<10) r += '  ' + d.tagName + '.' + (d.className||'').substring(0,80) + '\\n'; });

        // Column/measure/dimension tree items
        const columns = document.querySelectorAll('[class*=column], [class*=measure], [class*=dimension], [class*=metric], [class*=attribute]');
        r += '\\nCOLUMN/MEASURE/DIMENSION: ' + columns.length + '\\n';
        columns.forEach((c,i) => { if(i<20) r += '  ' + c.tagName + '.' + (c.className||'').substring(0,60) + ' = ' + c.textContent.trim().substring(0,60) + '\\n'; });

        // Visualization containers with bitech prefix
        const vizContainers = document.querySelectorAll('[class*=bitech-viz], [class*=dv-viz], [class*=visualization]');
        r += '\\nVIZ CONTAINERS: ' + vizContainers.length + '\\n';
        vizContainers.forEach((v,i) => { if(i<10) r += '  ' + v.tagName + '.' + (v.className||'').substring(0,80) + '\\n'; });

        // Grammar (OAC stores viz config in grammar elements)
        const grammars = document.querySelectorAll('[class*=grammar], [class*=config], [class*=layout]');
        r += '\\nGRAMMAR/CONFIG: ' + grammars.length + '\\n';
        grammars.forEach((g,i) => { if(i<10) r += '  ' + g.tagName + '.' + (g.className||'').substring(0,80) + '\\n'; });

        // Iframes (workbook might be in an iframe)
        const iframes = document.querySelectorAll('iframe');
        r += '\\nIFRAMES: ' + iframes.length + '\\n';
        iframes.forEach((f,i) => r += '  src=' + (f.src||'').substring(0,80) + '\\n');

        return r;
    }
    inspectWorkbook();
""")
print(f"\n{wb_dom}")

# ══════════════════════════════════════════════════════════════
# PART D: EXPAND SHARED FOLDERS IN CATALOG
# ══════════════════════════════════════════════════════════════
section("PART D: SHARED FOLDERS CONTENTS")

run(f"goto {OAC}?pageid=catalog", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)

# Click Shared Folders
js("""
    const items = document.querySelectorAll('[role=treeitem]');
    for (const item of items) {
        if (item.textContent.includes('Shared Folders')) {
            item.click();
            break;
        }
    }
""")
time.sleep(3)

# Get the list view contents (the right panel shows folder contents)
snap, _ = run("snapshot")
shot("13_shared_contents")

# Extract the folder/workbook list from the main content area
content_items = js("""
    // The catalog list view uses oj-table rows
    const rows = document.querySelectorAll('[role=row]');
    let items = [];
    rows.forEach(row => {
        const cells = row.querySelectorAll('[role=cell], [role=gridcell]');
        let name = '', type = '', owner = '', modified = '';
        cells.forEach((cell, i) => {
            const text = cell.textContent.trim().substring(0, 80);
            // Usually: checkbox, type icon, name, description, owner, modified
            if (i === 2 || i === 3) {  // name column varies
                if (text.length > 1 && !text.includes('Select') && text !== 'Favorite')
                    name = name || text;
            }
        });
        // Try to get name from the link inside the row
        const link = row.querySelector('a, [class*=name]');
        if (link) name = link.textContent.trim().substring(0, 80);
        if (name && name.length > 1) items.push(name);
    });
    'Shared folder contents: ' + items.length + '\\n' + items.join('\\n');
""")
print(content_items)

# Also get the text view
text, _ = run("text")
print(f"\nCatalog text (first 2000):\n{text[:2000]}")

print(f"\nAll screenshots in: {SHOTS}")
