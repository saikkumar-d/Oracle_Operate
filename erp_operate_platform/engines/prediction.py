"""
Prediction Engine — Cash flow forecasting, budget variance, procurement intelligence.
"""
import pandas as pd
import numpy as np
from data.schema import get_db


def forecast_cashflow(horizon_months=6):
    """Get cash flow predictions with actuals where available."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT * FROM predictions
        WHERE model_type = 'cashflow'
        ORDER BY target_period
    """, conn)
    conn.close()
    return df


def predict_budget_variance():
    """Get budget variance predictions."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT * FROM predictions
        WHERE model_type = 'budget_variance'
        ORDER BY target_period
    """, conn)
    conn.close()
    return df


def procurement_intelligence():
    """Get procurement spend predictions."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT * FROM predictions
        WHERE model_type = 'procurement_spend'
        ORDER BY target_period
    """, conn)
    conn.close()
    return df


def model_performance():
    """Get model accuracy metrics over time."""
    conn = get_db()
    models = pd.read_sql_query("SELECT * FROM model_registry", conn)
    predictions = pd.read_sql_query("""
        SELECT model_type, target_period, accuracy_score
        FROM predictions
        WHERE accuracy_score IS NOT NULL
        ORDER BY target_period
    """, conn)
    conn.close()
    return models, predictions


def get_all_predictions():
    """Get all predictions across model types."""
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT p.*, mr.version, mr.drift_status
        FROM predictions p
        LEFT JOIN model_registry mr ON p.model_type = mr.model_type
        ORDER BY p.model_type, p.target_period
    """, conn)
    conn.close()
    return df
