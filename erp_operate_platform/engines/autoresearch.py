"""
Autoresearch Engine — ERP Decision Loop overnight cycle.
Scans signals, scores opportunities, surfaces decisions, recalibrates priors.
"""
import json
import random
import uuid
from datetime import datetime
import numpy as np
import pandas as pd
from data.schema import get_db


DEFAULT_CHARTER = {
    "objective": "Maximize ERP value realization through intelligent release adoption, process optimization, and enhancement prioritization",
    "signal_types": [
        "process_kpi_anomaly",
        "release_feature_opportunity",
        "enhancement_roi_threshold",
        "prediction_accuracy_drift",
        "config_compatibility_risk",
    ],
    "thresholds": {
        "exception_rate_alert": 0.10,
        "cycle_time_deviation_pct": 0.20,
        "min_enhancement_roi": 100000,
        "prediction_accuracy_floor": 0.80,
    },
    "promotion_threshold": 6.0,
}


def run_erp_autoresearch(charter=None):
    """Execute one decision loop cycle for ERP operate."""
    if charter is None:
        charter = DEFAULT_CHARTER

    run_id = str(uuid.uuid4())[:8]
    start_time = datetime.now()
    conn = get_db()
    signals = []

    # ── SENSE: Scan for signals ──

    # 1. Process KPI anomalies
    latest_kpis = pd.read_sql_query("""
        SELECT pk.*, pa.process_name, pa.target_cycle_time_hours
        FROM process_kpis pk
        JOIN process_areas pa ON pk.process_area_id = pa.process_area_id
        WHERE pk.period = (SELECT MAX(period) FROM process_kpis)
    """, conn)

    for _, kpi in latest_kpis.iterrows():
        if kpi['exception_rate'] > charter['thresholds']['exception_rate_alert']:
            signals.append({
                "type": "process_kpi_anomaly",
                "severity": "high",
                "area": kpi['process_name'],
                "detail": f"Exception rate {kpi['exception_rate']:.1%} exceeds {charter['thresholds']['exception_rate_alert']:.0%} threshold",
                "metric": "exception_rate",
                "value": kpi['exception_rate'],
            })

        if kpi['target_cycle_time_hours'] > 0:
            deviation = (kpi['avg_cycle_time_hours'] - kpi['target_cycle_time_hours']) / kpi['target_cycle_time_hours']
            if deviation > charter['thresholds']['cycle_time_deviation_pct']:
                signals.append({
                    "type": "process_kpi_anomaly",
                    "severity": "medium",
                    "area": kpi['process_name'],
                    "detail": f"Cycle time {kpi['avg_cycle_time_hours']:.1f}h is {deviation:.0%} above target {kpi['target_cycle_time_hours']:.1f}h",
                    "metric": "cycle_time",
                    "value": kpi['avg_cycle_time_hours'],
                })

    # 2. Release feature opportunities (pending features with high ROI)
    pending_features = pd.read_sql_query("""
        SELECT rf.*, om.module_name
        FROM release_features rf
        JOIN oracle_modules om ON rf.module_id = om.module_id
        WHERE rf.adoption_status = 'pending' AND rf.ai_classification = 'beneficial'
        ORDER BY rf.roi_estimate DESC
        LIMIT 10
    """, conn)

    for _, feat in pending_features.iterrows():
        if feat['roi_estimate'] > 50000:
            signals.append({
                "type": "release_feature_opportunity",
                "severity": "medium",
                "area": feat['module_name'],
                "detail": f"'{feat['title']}' available for adoption — est. ROI ${feat['roi_estimate']:,.0f}",
                "feature_id": feat['feature_id'],
                "roi": feat['roi_estimate'],
            })

    # 3. High-ROI enhancements in backlog
    enhancements = pd.read_sql_query("""
        SELECT * FROM enhancements
        WHERE status = 'backlog' AND projected_annual_savings > ?
        ORDER BY priority_roi DESC LIMIT 5
    """, conn, params=[charter['thresholds']['min_enhancement_roi']])

    for _, enh in enhancements.iterrows():
        signals.append({
            "type": "enhancement_roi_threshold",
            "severity": "low",
            "area": enh['title'],
            "detail": f"Enhancement '{enh['title']}' in backlog with ${enh['projected_annual_savings']:,.0f}/yr projected savings",
            "enhancement_id": enh['enhancement_id'],
        })

    # 4. Prediction accuracy drift
    predictions = pd.read_sql_query("""
        SELECT model_type, AVG(accuracy_score) as avg_accuracy
        FROM predictions
        WHERE accuracy_score IS NOT NULL
        GROUP BY model_type
    """, conn)

    for _, pred in predictions.iterrows():
        if pred['avg_accuracy'] < charter['thresholds']['prediction_accuracy_floor']:
            signals.append({
                "type": "prediction_accuracy_drift",
                "severity": "high",
                "area": pred['model_type'],
                "detail": f"{pred['model_type']} model accuracy {pred['avg_accuracy']:.1%} below {charter['thresholds']['prediction_accuracy_floor']:.0%} floor — retraining recommended",
            })

    conn.close()

    # ── Build result ──
    duration = (datetime.now() - start_time).total_seconds()

    high_signals = [s for s in signals if s['severity'] == 'high']
    med_signals = [s for s in signals if s['severity'] == 'medium']

    result = {
        "run_id": run_id,
        "run_date": start_time.isoformat(),
        "charter": charter,
        "signals_detected": len(signals),
        "high_severity": len(high_signals),
        "medium_severity": len(med_signals),
        "signals": signals,
        "duration_seconds": round(duration, 1),
    }

    return result


def generate_morning_brief(run_result=None):
    """Generate or retrieve the latest morning brief."""
    conn = get_db()

    if run_result is None:
        # Return latest stored brief
        brief = conn.execute(
            "SELECT * FROM morning_briefs ORDER BY brief_date DESC LIMIT 1"
        ).fetchone()
        conn.close()
        if brief:
            return dict(brief)
        return None

    signals = run_result['signals']
    high = [s for s in signals if s['severity'] == 'high']
    med = [s for s in signals if s['severity'] == 'medium']

    headline = f"{len(signals)} signals detected: {len(high)} high-severity, {len(med)} medium."
    if high:
        headline += f" Top: {high[0]['detail'][:80]}"

    actions = []
    for s in sorted(signals, key=lambda x: {'high': 0, 'medium': 1, 'low': 2}[x['severity']]):
        actions.append({
            "priority": s['severity'],
            "action": s['detail'],
            "area": s.get('area', 'General'),
            "type": s['type'],
        })

    brief = {
        "headline": headline,
        "summary": f"Overnight scan tested {run_result['charter']['objective']}. "
                   f"Found {len(signals)} actionable signals across ERP operations.",
        "signals_detected": len(signals),
        "actions": actions[:10],
        "run_date": run_result['run_date'],
        "duration": f"{run_result['duration_seconds']:.1f}s",
    }

    conn.close()
    return brief


def get_morning_briefs(limit=14):
    """Get recent morning briefs."""
    conn = get_db()
    df = pd.read_sql_query(
        "SELECT * FROM morning_briefs ORDER BY brief_date DESC LIMIT ?",
        conn, params=[limit]
    )
    conn.close()
    return df


def get_benchmark_priors():
    """Get current benchmark priors."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT bp.*, om.module_name
        FROM benchmark_priors bp
        LEFT JOIN oracle_modules om ON bp.module_id = om.module_id
        ORDER BY bp.prior_type, bp.module_id
    """, conn)
    conn.close()
    return df


def recalibrate_prior(prior_type, module_id, observation):
    """Bayesian update of a benchmark prior based on observed outcome."""
    conn = get_db()
    prior = conn.execute(
        "SELECT * FROM benchmark_priors WHERE prior_type = ? AND module_id = ?",
        (prior_type, module_id)
    ).fetchone()

    if not prior:
        conn.close()
        return None

    n = prior['sample_size']
    old_mean = prior['prior_mean']
    new_n = n + 1
    new_mean = (old_mean * n + observation) / new_n
    new_std = prior['prior_std'] * 0.95

    conn.execute("""
        UPDATE benchmark_priors SET
            prior_mean = ?, prior_std = ?, sample_size = ?,
            last_updated = ?, version = version + 1
        WHERE prior_type = ? AND module_id = ?
    """, (round(new_mean, 4), round(new_std, 4), new_n,
          datetime.now().isoformat(), prior_type, module_id))
    conn.commit()

    result = {
        "prior_type": prior_type,
        "module_id": module_id,
        "old_mean": old_mean,
        "new_mean": round(new_mean, 4),
        "observation": observation,
        "new_sample_size": new_n,
        "new_version": prior['version'] + 1,
    }
    conn.close()
    return result
