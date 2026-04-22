"""
Enhancement Engine — Backlog ranking, ROI estimation, outcome tracking.
"""
import pandas as pd
from data.schema import get_db


def rank_enhancements(method='roi'):
    """Return enhancement backlog ranked by ROI or political priority."""
    conn = get_db()
    order = "priority_roi DESC" if method == 'roi' else "priority_political DESC"
    df = pd.read_sql_query(f"""
        SELECT e.*, pa.process_name, om.module_name
        FROM enhancements e
        JOIN oracle_modules om ON e.module_id = om.module_id
        LEFT JOIN process_areas pa ON e.process_area_id = pa.process_area_id
        ORDER BY {order}
    """, conn)
    conn.close()
    return df


def get_enhancement_comparison():
    """Show the gap between political priority ranking and ROI ranking."""
    roi_ranked = rank_enhancements('roi').reset_index(drop=True)
    roi_ranked['roi_rank'] = range(1, len(roi_ranked) + 1)

    pol_ranked = rank_enhancements('political').reset_index(drop=True)
    pol_ranked['political_rank'] = range(1, len(pol_ranked) + 1)

    merged = roi_ranked[['enhancement_id', 'title', 'roi_rank', 'priority_roi',
                         'priority_political', 'projected_annual_savings', 'effort_hours', 'status']].merge(
        pol_ranked[['enhancement_id', 'political_rank']], on='enhancement_id'
    )
    merged['rank_gap'] = abs(merged['roi_rank'] - merged['political_rank'])
    return merged.sort_values('rank_gap', ascending=False)


def get_enhancement_outcomes():
    """Get enhancements with actual outcomes vs projected."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT e.enhancement_id, e.title, e.process_area_id, e.module_id,
               e.effort_hours as estimated_effort, e.projected_annual_savings,
               eo.actual_effort, eo.actual_savings_annual, eo.adoption_rate,
               eo.user_satisfaction, eo.completed_date,
               pa.process_name, om.module_name
        FROM enhancement_outcomes eo
        JOIN enhancements e ON eo.enhancement_id = e.enhancement_id
        JOIN oracle_modules om ON e.module_id = om.module_id
        LEFT JOIN process_areas pa ON e.process_area_id = pa.process_area_id
    """, conn)
    conn.close()

    if not df.empty:
        df['effort_accuracy'] = df['actual_effort'] / df['estimated_effort']
        df['savings_accuracy'] = df['actual_savings_annual'] / df['projected_annual_savings']
    return df


def get_cumulative_value():
    """Calculate cumulative projected value if enhancements were implemented in ROI order."""
    ranked = rank_enhancements('roi')
    ranked = ranked[ranked['status'].isin(['backlog', 'approved'])].copy()
    ranked['cumulative_savings'] = ranked['projected_annual_savings'].cumsum()
    ranked['cumulative_effort'] = ranked['effort_hours'].cumsum()
    return ranked
