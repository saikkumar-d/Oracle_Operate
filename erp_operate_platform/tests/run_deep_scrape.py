"""
Live OAC deep scrape — opens each dashboard to extract canvases, filters, visualizations.
"""
import sys
import logging
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLATFORM_DIR))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from engines.oac_scraper import scrape_oac_dashboards, get_dashboard_catalog, get_dashboard_detail
from data.schema import get_db
import pandas as pd

def progress(current, total, msg):
    bar = "#" * int(40 * current / max(total, 1)) + "-" * (40 - int(40 * current / max(total, 1)))
    print(f"  [{bar}] {current}/{total}  {msg}")

print("=" * 60)
print("OAC DEEP SCRAPE")
print("=" * 60)

print("\nRunning deep scrape...")
print("-" * 60)

result = scrape_oac_dashboards(deep_scrape=True, progress_callback=progress)

print("-" * 60)
print(f"\nSuccess: {result['success']}")
print(f"Dashboards found: {result.get('dashboards_found', 0)}")
print(f"Deep scraped: {result.get('deep_scraped', 0)}")
if result.get("error"):
    print(f"ERROR: {result['error']}")

if result["success"]:
    conn = get_db()
    dashboards = pd.read_sql_query("SELECT COUNT(*) as cnt FROM oac_dashboards", conn).iloc[0]["cnt"]
    canvases = pd.read_sql_query("SELECT COUNT(*) as cnt FROM oac_canvases", conn).iloc[0]["cnt"]
    vizs = pd.read_sql_query("SELECT COUNT(*) as cnt FROM oac_visualizations", conn).iloc[0]["cnt"]
    filters = pd.read_sql_query("SELECT COUNT(*) as cnt FROM oac_filters", conn).iloc[0]["cnt"]
    print(f"\nDB totals: {dashboards} dashboards, {canvases} canvases, {vizs} visualizations, {filters} filters")

    # Show detail for first 5 dashboards that have canvases
    df = pd.read_sql_query("""
        SELECT d.name, d.cloud,
               COUNT(DISTINCT c.canvas_id) as canvas_count,
               COUNT(DISTINCT v.viz_id) as viz_count,
               COUNT(DISTINCT f.filter_id) as filter_count
        FROM oac_dashboards d
        LEFT JOIN oac_canvases c ON d.dashboard_id = c.dashboard_id
        LEFT JOIN oac_visualizations v ON c.canvas_id = v.canvas_id
        LEFT JOIN oac_filters f ON d.dashboard_id = f.dashboard_id
        GROUP BY d.dashboard_id, d.name, d.cloud
        HAVING canvas_count > 0 OR viz_count > 0 OR filter_count > 0
        ORDER BY canvas_count DESC
        LIMIT 10
    """, conn)

    if not df.empty:
        print("\nTop dashboards with detail:")
        for _, row in df.iterrows():
            print(f"  {row['name'][:50]:50} | {row['canvas_count']} canvases, {row['viz_count']} vizs, {row['filter_count']} filters")
    else:
        print("\nNo dashboards with canvas/viz/filter data yet.")

    conn.close()

print("\n" + "=" * 60)
print("DONE")
