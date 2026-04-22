"""
Release Engine — Oracle Cloud quarterly release scanning, classification, and adoption planning.
"""
import json
import pandas as pd
from data.schema import get_db


def get_releases():
    conn = get_db()
    df = pd.read_sql_query("SELECT * FROM releases ORDER BY release_date DESC", conn)
    conn.close()
    return df


def scan_release(release_id):
    """Return all features for a release with AI classification and risk/ROI scores."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT rf.*, om.module_name
        FROM release_features rf
        JOIN oracle_modules om ON rf.module_id = om.module_id
        WHERE rf.release_id = ?
        ORDER BY rf.impact_score DESC
    """, conn, params=[release_id])
    conn.close()
    return df


def get_implementation_blueprint():
    """Return the client's implementation fingerprint — which functional areas are enabled/disabled."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT fa.*, om.module_name
        FROM functional_areas fa
        JOIN oracle_modules om ON fa.module_id = om.module_id
        ORDER BY fa.module_id, fa.is_enabled DESC, fa.area_name
    """, conn)
    conn.close()
    return df


def generate_adoption_plan(release_id):
    """Generate must-fix / adopt / defer / not-applicable plan for a release.
    Uses implementation blueprint to filter out features for functional areas
    the client has not implemented."""
    features = scan_release(release_id)
    if features.empty:
        return {"must_fix": [], "adopt": [], "defer": [], "not_applicable": [], "summary": {}}

    # Separate features that don't apply to this client's implementation
    not_applicable = features[features['ai_classification'] == 'not_applicable'].copy()
    applicable = features[features['ai_classification'] != 'not_applicable'].copy()

    must_fix = applicable[applicable['ai_classification'].isin(['critical', 'risk'])].copy()
    adopt = applicable[(applicable['ai_classification'] == 'beneficial') & (applicable['roi_estimate'] > 30000)].copy()
    defer = applicable[~applicable['feature_id'].isin(
        list(must_fix['feature_id']) + list(adopt['feature_id'])
    )].copy()

    summary = {
        "total_features": len(features),
        "applicable_features": len(applicable),
        "not_applicable": len(not_applicable),
        "must_fix": len(must_fix),
        "adopt": len(adopt),
        "defer": len(defer),
        "total_effort_must_fix": must_fix['effort_hours'].sum(),
        "total_effort_adopt": adopt['effort_hours'].sum(),
        "total_roi_adopt": adopt['roi_estimate'].sum(),
        "configs_affected": len(applicable[applicable['affected_configs'].notna()]),
        "noise_filtered_pct": round(len(not_applicable) / max(len(features), 1) * 100, 1),
    }

    return {
        "must_fix": must_fix,
        "adopt": adopt,
        "defer": defer,
        "not_applicable": not_applicable,
        "summary": summary,
    }


def get_adoption_history(release_id=None):
    """Get adoption decisions and outcomes for past releases."""
    conn = get_db()
    query = """
        SELECT ra.*, rf.title, rf.module_id, rf.ai_classification, rf.roi_estimate,
               rf.effort_hours as estimated_effort, om.module_name
        FROM release_adoption ra
        JOIN release_features rf ON ra.feature_id = rf.feature_id
        JOIN oracle_modules om ON rf.module_id = om.module_id
    """
    if release_id:
        query += " WHERE rf.release_id = ?"
        df = pd.read_sql_query(query, conn, params=[release_id])
    else:
        df = pd.read_sql_query(query, conn)
    conn.close()
    return df


def get_config_risk_assessment(release_id):
    """Check which custom configs are affected by a release."""
    conn = get_db()
    features = pd.read_sql_query(
        "SELECT * FROM release_features WHERE release_id = ? AND affected_configs IS NOT NULL",
        conn, params=[release_id]
    )
    configs = pd.read_sql_query("SELECT * FROM custom_configs", conn)
    conn.close()

    risks = []
    for _, feat in features.iterrows():
        affected = json.loads(feat['affected_configs']) if feat['affected_configs'] else []
        for cfg_id in affected:
            cfg = configs[configs['config_id'] == cfg_id]
            if not cfg.empty:
                cfg_row = cfg.iloc[0]
                risks.append({
                    "feature_id": feat['feature_id'],
                    "feature_title": feat['title'],
                    "config_id": cfg_id,
                    "config_name": cfg_row['config_name'],
                    "config_type": cfg_row['config_type'],
                    "risk_level": cfg_row['risk_level'],
                    "dependencies": cfg_row['dependency_count'],
                })

    return pd.DataFrame(risks) if risks else pd.DataFrame()
