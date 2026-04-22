"""
Focused OAC inspection — Subject Areas, open a workbook, Shared Folders.
Assumes browser session is still alive from previous scripts.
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
    tmp = Path(tempfile.gettempdir()) / "oac_final_js.js"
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
# 1: Get ALL data objects with types
# ══════════════════════════════════════════════════════════════
section("1. ALL DATA OBJECTS WITH TYPES")

run(f"goto {OAC}?pageid=home", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)

# Click Data filter
js("""
    const filters = document.querySelectorAll('.bitech-artifact-filter');
    for (const f of filters) {
        if (f.textContent.trim() === 'Data') { f.click(); break; }
    }
""")
time.sleep(3)

# Switch to List View for more detail
js("""
    const radios = document.querySelectorAll('[role=radio]');
    for (const r of radios) {
        if (r.textContent.includes('List View') || r.getAttribute('aria-label') === ' List View') {
            r.click();
            break;
        }
    }
""")
time.sleep(2)

# Scroll and collect all data items from list view (which shows type + name + owner)
all_data = js("""
    // Collect all visible artifact items with their type info
    const items = document.querySelectorAll('.bitech-artifact-grid-view, .bitech-artifact-list-view, [class*=bitech-artifact]');
    let results = [];
    items.forEach(item => {
        const name = item.querySelector('.bitech-artifact-name');
        const typeIcon = item.querySelector('.bitech-artifact-type, [class*=type-icon], img[alt]');
        const owner = item.querySelector('.bitech-artifact-owner, [class*=owner]');
        if (name) {
            const n = name.textContent.trim();
            const t = typeIcon ? (typeIcon.getAttribute('alt') || typeIcon.textContent.trim() || '') : '';
            const o = owner ? owner.textContent.trim() : '';
            if (n.length > 1) results.push(t + ' | ' + n + ' | ' + o);
        }
    });
    'Total: ' + results.length + '\\n' + results.join('\\n');
""")
print(all_data[:3000])
shot("20_data_list_view")

# ══════════════════════════════════════════════════════════════
# 2: Filter by Subject Area type specifically
# ══════════════════════════════════════════════════════════════
section("2. SUBJECT AREAS ONLY")

# Type the filter: Subject Area
print("Filtering by Subject Area type...")
# Click the "Type" dropdown in search bar
result = js("""
    // Look for the type filter token
    const tokens = document.querySelectorAll('.filtertoken, [class*=filter-token]');
    let found = false;
    for (const t of tokens) {
        if (t.textContent.includes('Type')) {
            t.click();
            found = true;
            break;
        }
    }

    // Also try clicking "Subject Area" in the quick-search menu
    if (!found) {
        const menuItems = document.querySelectorAll('.bi-quicksearchmenu-item, [class*=sense]');
        for (const mi of menuItems) {
            if (mi.textContent.trim() === 'Subject Area') {
                mi.click();
                found = true;
                break;
            }
        }
    }
    found ? 'clicked' : 'not found';
""")
print(f"  Filter click: {result}")
time.sleep(3)

# Get the filtered results
text, _ = run("text")
# Extract artifact names
sa_names = js("""
    const names = document.querySelectorAll('.bitech-artifact-name');
    let items = [];
    names.forEach(n => {
        const text = n.textContent.trim();
        if (text && text.length > 1) items.push(text);
    });
    'Subject Areas: ' + items.length + '\\n' + items.join('\\n');
""")
print(sa_names)
shot("21_subject_areas_filtered")

# ══════════════════════════════════════════════════════════════
# 3: OPEN WORKBOOK — click the cell element
# ══════════════════════════════════════════════════════════════
section("3. OPEN WORKBOOK VIA CELL CLICK")

# Go back to home, workbooks and reports
run(f"goto {OAC}?pageid=home", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)

# Find Revenue Analysis cell in the snapshot and click it
snap, _ = run("snapshot")
rev_ref = None
for line in snap.splitlines():
    if "Revenue Analysis" in line and ("cell" in line or "text" in line):
        m = re.match(r"(@e\d+)", line.strip())
        if m:
            rev_ref = m.group(1)
            print(f"Found: {line.strip()}")
            break

if rev_ref:
    # Double-click using browse
    print(f"Double-clicking {rev_ref}...")
    run(f"click {rev_ref}")
    time.sleep(1)
    run(f"click {rev_ref}")
    time.sleep(10)
    run("wait --networkidle", timeout=60)
    time.sleep(3)

cur, _ = run("url")
print(f"URL: {cur}")
shot("22_workbook_opened")

snap, _ = run("snapshot")
print(f"\nSnapshot ({len(snap.splitlines())} elements):")
for line in snap.splitlines()[:80]:
    print(f"  {line.strip()}")

text, _ = run("text")
print(f"\nText (first 2000):\n{text[:2000]}")

# If workbook loaded, inspect its interior
wb_dom = js("""
    let r = '';
    // All elements with their roles
    const allRoles = document.querySelectorAll('[role]');
    let roleCounts = {};
    allRoles.forEach(el => {
        const role = el.getAttribute('role');
        roleCounts[role] = (roleCounts[role] || 0) + 1;
    });
    r += 'ROLES:\\n';
    Object.entries(roleCounts).sort((a,b) => b[1]-a[1]).forEach(([role, count]) => {
        r += '  ' + role + ': ' + count + '\\n';
    });

    // All unique class prefixes that look OAC-specific
    const allEls = document.querySelectorAll('*');
    let classPrefixes = new Set();
    allEls.forEach(el => {
        const cls = (el.className || '').toString();
        if (cls.includes('bics') || cls.includes('bitech') || cls.includes('dv-') ||
            cls.includes('viz') || cls.includes('canvas') || cls.includes('data-')) {
            classPrefixes.add(cls.split(' ')[0].substring(0, 40));
        }
    });
    r += '\\nOAC CLASS PREFIXES: ' + classPrefixes.size + '\\n';
    [...classPrefixes].sort().slice(0, 40).forEach(c => r += '  ' + c + '\\n');

    r;
""")
print(f"\n{wb_dom}")

# ══════════════════════════════════════════════════════════════
# 4: SHARED FOLDERS — properly click and get contents
# ══════════════════════════════════════════════════════════════
section("4. SHARED FOLDERS CONTENTS")

run(f"goto {OAC}?pageid=catalog", timeout=60)
run("wait --networkidle", timeout=60)
time.sleep(5)

# Click Shared Folders treeitem
result = js("""
    const items = document.querySelectorAll('[role=treeitem]');
    let clicked = false;
    for (const item of items) {
        if (item.textContent.includes('Shared Folders')) {
            // Click the text span inside, not the item itself
            const span = item.querySelector('span') || item;
            span.click();
            clicked = true;
            break;
        }
    }
    clicked ? 'clicked' : 'not found';
""")
print(f"Shared Folders click: {result}")
time.sleep(3)

snap, _ = run("snapshot")
shot("23_shared_folders")

text, _ = run("text")
print(f"\nCatalog text:\n{text[:3000]}")

print(f"\nAll screenshots in: {SHOTS}")
