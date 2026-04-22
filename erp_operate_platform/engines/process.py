"""
Process Engine — Process mining, bottleneck detection, KPI tracking, workaround detection.
"""
import pandas as pd
from data.schema import get_db


def get_process_kpis(process_area_id=None, periods=12):
    """Get KPI time series for a process area or all areas."""
    conn = get_db()
    if process_area_id:
        df = pd.read_sql_query("""
            SELECT pk.*, pa.process_name, pa.module_id
            FROM process_kpis pk
            JOIN process_areas pa ON pk.process_area_id = pa.process_area_id
            WHERE pk.process_area_id = ?
            ORDER BY pk.period DESC LIMIT ?
        """, conn, params=[process_area_id, periods])
    else:
        df = pd.read_sql_query("""
            SELECT pk.*, pa.process_name, pa.module_id
            FROM process_kpis pk
            JOIN process_areas pa ON pk.process_area_id = pa.process_area_id
            ORDER BY pk.period DESC
        """, conn)
    conn.close()
    return df


def detect_bottlenecks(top_n=10):
    """Identify processes with the worst KPI performance in the latest period."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT pk.*, pa.process_name, pa.target_cycle_time_hours, pa.module_id,
               om.module_name
        FROM process_kpis pk
        JOIN process_areas pa ON pk.process_area_id = pa.process_area_id
        JOIN oracle_modules om ON pa.module_id = om.module_id
        WHERE pk.period = (SELECT MAX(period) FROM process_kpis)
        ORDER BY (pk.avg_cycle_time_hours / NULLIF(pa.target_cycle_time_hours, 0)) DESC
        LIMIT ?
    """, conn, params=[top_n])
    conn.close()

    if not df.empty:
        df['cycle_ratio'] = df['avg_cycle_time_hours'] / df['target_cycle_time_hours']
        df['gap_hours'] = df['avg_cycle_time_hours'] - df['target_cycle_time_hours']
    return df


def detect_workarounds(min_rate=0.05):
    """Identify process areas with high workaround/abandonment rates."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT
            pt.process_area_id,
            pa.process_name,
            om.module_name,
            COUNT(*) as total_transactions,
            SUM(CASE WHEN pt.is_workaround = 1 THEN 1 ELSE 0 END) as workaround_count,
            SUM(CASE WHEN pt.status = 'abandoned' THEN 1 ELSE 0 END) as abandoned_count,
            SUM(CASE WHEN pt.status = 'exception' THEN 1 ELSE 0 END) as exception_count,
            ROUND(CAST(SUM(CASE WHEN pt.is_workaround = 1 THEN 1 ELSE 0 END) AS FLOAT) / COUNT(*), 3) as workaround_rate,
            ROUND(CAST(SUM(CASE WHEN pt.status = 'abandoned' THEN 1 ELSE 0 END) AS FLOAT) / COUNT(*), 3) as abandon_rate
        FROM process_transactions pt
        JOIN process_areas pa ON pt.process_area_id = pa.process_area_id
        JOIN oracle_modules om ON pa.module_id = om.module_id
        GROUP BY pt.process_area_id, pa.process_name, om.module_name
        HAVING workaround_rate >= ? OR abandon_rate >= ?
        ORDER BY workaround_rate DESC
    """, conn, params=[min_rate, min_rate])
    conn.close()
    return df


def get_exception_analysis():
    """Analyze exception types across all process areas."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT
            pa.process_name,
            pt.exception_type,
            COUNT(*) as count,
            AVG(pt.duration_seconds) as avg_duration
        FROM process_transactions pt
        JOIN process_areas pa ON pt.process_area_id = pa.process_area_id
        WHERE pt.exception_type IS NOT NULL
        GROUP BY pa.process_name, pt.exception_type
        ORDER BY count DESC
    """, conn)
    conn.close()
    return df


def get_user_role_analysis():
    """Analyze transaction patterns by user role."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT
            ur.role_name,
            pa.process_name,
            COUNT(*) as transactions,
            SUM(CASE WHEN pt.status = 'exception' THEN 1 ELSE 0 END) as exceptions,
            ROUND(CAST(SUM(CASE WHEN pt.status = 'exception' THEN 1 ELSE 0 END) AS FLOAT) / COUNT(*), 3) as exception_rate,
            ROUND(AVG(pt.duration_seconds), 1) as avg_duration_sec
        FROM process_transactions pt
        JOIN user_roles ur ON pt.user_role_id = ur.role_id
        JOIN process_areas pa ON pt.process_area_id = pa.process_area_id
        GROUP BY ur.role_name, pa.process_name
        ORDER BY exception_rate DESC
    """, conn)
    conn.close()
    return df


def get_process_improvements():
    """Get all process improvements with status."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT pi.*, pa.process_name, om.module_name
        FROM process_improvements pi
        JOIN process_areas pa ON pi.process_area_id = pa.process_area_id
        JOIN oracle_modules om ON pa.module_id = om.module_id
        ORDER BY pi.projected_savings DESC
    """, conn)
    conn.close()
    return df


def compare_process_areas():
    """Compare all process areas on key metrics for the latest period."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT
            pa.process_area_id, pa.process_name, pa.module_id, om.module_name,
            pa.target_cycle_time_hours,
            pk.avg_cycle_time_hours, pk.exception_rate, pk.automation_rate,
            pk.throughput, pk.cost_per_transaction, pk.sla_compliance_pct
        FROM process_kpis pk
        JOIN process_areas pa ON pk.process_area_id = pa.process_area_id
        JOIN oracle_modules om ON pa.module_id = om.module_id
        WHERE pk.period = (SELECT MAX(period) FROM process_kpis)
        ORDER BY pk.sla_compliance_pct ASC
    """, conn)
    conn.close()
    return df
