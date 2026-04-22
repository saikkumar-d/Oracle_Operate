"""
Full FDI-aware OAC scrape — workbooks, subject areas, datasets, folders.
"""
import sys, logging
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLATFORM_DIR))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from engines.oac_scraper import (
    scrape_oac_dashboards, get_instance_summary, get_subject_areas, get_datasets, get_shared_folders
)

def progress(current, total, msg):
    bar = "#" * int(40 * current / max(total, 1)) + "-" * (40 - int(40 * current / max(total, 1)))
    print(f"  [{bar}] {current}/{total}  {msg}")

print("=" * 60)
print("FDI INSTANCE SCRAPE")
print("=" * 60)

result = scrape_oac_dashboards(deep_scrape=False, progress_callback=progress)

print("-" * 60)
print(f"Success: {result['success']}")
if result.get("error"):
    print(f"ERROR: {result['error']}")
    sys.exit(1)

summary = get_instance_summary()
print(f"\n{'='*60}")
print(f"INSTANCE SUMMARY")
print(f"{'='*60}")
print(f"  Workbooks:      {summary['workbooks']}")
print(f"  Subject Areas:  {summary['subject_areas']}")
print(f"  Datasets:       {summary['datasets']}")
print(f"  Shared Folders: {summary['folders']}")

if summary['sa_by_cloud']:
    print(f"\n  Subject Areas by Cloud:")
    for row in summary['sa_by_cloud']:
        print(f"    {row['cloud']:20} {row['count']}")

sa_df = get_subject_areas()
if not sa_df.empty:
    print(f"\n{'='*60}")
    print(f"SUBJECT AREAS ({len(sa_df)})")
    print(f"{'='*60}")
    for _, row in sa_df.iterrows():
        print(f"  [{row['cloud']:15}] {row['domain'] or row['name']}")

ds_df = get_datasets()
if not ds_df.empty:
    print(f"\n{'='*60}")
    print(f"DATASETS ({len(ds_df)})")
    print(f"{'='*60}")
    for _, row in ds_df.iterrows():
        owner = row['owner'][:25] if row['owner'] else ''
        print(f"  {row['name']:50} {owner}")

folders_df = get_shared_folders()
if not folders_df.empty:
    print(f"\n{'='*60}")
    print(f"SHARED FOLDERS ({len(folders_df)})")
    print(f"{'='*60}")
    for _, row in folders_df.iterrows():
        print(f"  {row['name']}")

print(f"\n{'='*60}")
print("DONE")
