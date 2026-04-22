"""
Live OAC scraper runner — executes against the real FDI instance.
Prints detailed progress to stdout for diagnostics.
"""
import sys
import json
import logging
from pathlib import Path

# Resolve imports
PLATFORM_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLATFORM_DIR))

logging.basicConfig(level=logging.DEBUG, format="%(asctime)s %(name)s %(levelname)s %(message)s")

from engines.oac_scraper import (
    scrape_oac_dashboards, get_dashboard_catalog, BROWSE_BIN, _load_env, _check_browse_binary
)

def progress(current, total, msg):
    bar = "#" * int(40 * current / max(total, 1)) + "-" * (40 - int(40 * current / max(total, 1)))
    print(f"  [{bar}] {current}/{total}  {msg}")

print("=" * 60)
print("OAC LIVE SCRAPE")
print("=" * 60)

# Pre-flight checks
print(f"\n1. Browse binary: {BROWSE_BIN}")
print(f"   Exists: {BROWSE_BIN.exists()}")
try:
    _check_browse_binary()
    print("   OK")
except FileNotFoundError as e:
    print(f"   FAIL: {e}")
    sys.exit(1)

env = _load_env()
print(f"\n2. Credentials loaded from .env:")
print(f"   Instance: {env.get('FDI_INSTANCE_URL', 'MISSING')}")
print(f"   Username: {env.get('FDI_USERNAME', 'MISSING')}")
print(f"   Password: {'*' * len(env.get('FDI_PASSWORD', '')) if env.get('FDI_PASSWORD') else 'MISSING'}")

if not all([env.get('FDI_INSTANCE_URL'), env.get('FDI_USERNAME'), env.get('FDI_PASSWORD')]):
    print("\n   FAIL: Missing credentials in .env")
    sys.exit(1)

print("\n3. Running catalog scrape (shallow, no deep scrape)...")
print("-" * 60)

result = scrape_oac_dashboards(deep_scrape=False, progress_callback=progress)

print("-" * 60)
print(f"\n4. Result:")
print(f"   Success: {result['success']}")
print(f"   Dashboards found: {result.get('dashboards_found', 0)}")
print(f"   Scrape date: {result.get('scrape_date', 'N/A')}")
if result.get("error"):
    print(f"   ERROR: {result['error']}")

if result["success"] and result.get("dashboards_found", 0) > 0:
    print(f"\n5. Querying stored catalog...")
    df = get_dashboard_catalog()
    print(f"   Total rows in DB: {len(df)}")
    if not df.empty:
        print(f"\n   By cloud:")
        for cloud, count in df['cloud'].value_counts().items():
            print(f"     {cloud}: {count}")
        print(f"\n   By category:")
        for cat, count in df['category'].value_counts().items():
            print(f"     {cat}: {count}")
        print(f"\n   Sample dashboards:")
        for _, row in df.head(10).iterrows():
            print(f"     [{row['cloud']}] {row['category']} — {row['name']}")

print("\n" + "=" * 60)
print("DONE")
