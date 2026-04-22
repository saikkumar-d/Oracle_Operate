"""
ERP Operate Decision Loop — Database Schema
SQLite with WAL mode. Enterprise-wide dimensions: Module, Process Area, Release, User Role.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'erp_operate.db')


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    # ── Reference Tables ──

    c.execute("""
        CREATE TABLE IF NOT EXISTS oracle_modules (
            module_id TEXT PRIMARY KEY,
            module_name TEXT NOT NULL,
            category TEXT NOT NULL,
            usage_level TEXT DEFAULT 'high',
            config_count INTEGER DEFAULT 0,
            annual_transaction_volume INTEGER DEFAULT 0
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS process_areas (
            process_area_id TEXT PRIMARY KEY,
            process_name TEXT NOT NULL,
            module_id TEXT NOT NULL,
            owner_role TEXT,
            volume_monthly INTEGER DEFAULT 0,
            avg_cycle_time_hours REAL DEFAULT 0,
            target_cycle_time_hours REAL DEFAULT 0,
            automation_rate REAL DEFAULT 0,
            FOREIGN KEY (module_id) REFERENCES oracle_modules(module_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS user_roles (
            role_id TEXT PRIMARY KEY,
            role_name TEXT NOT NULL,
            module_id TEXT NOT NULL,
            headcount INTEGER DEFAULT 0,
            avg_transactions_per_day INTEGER DEFAULT 0,
            FOREIGN KEY (module_id) REFERENCES oracle_modules(module_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS custom_configs (
            config_id TEXT PRIMARY KEY,
            config_name TEXT NOT NULL,
            module_id TEXT NOT NULL,
            config_type TEXT NOT NULL,
            risk_level TEXT DEFAULT 'low',
            dependency_count INTEGER DEFAULT 0,
            last_modified TEXT,
            description TEXT,
            FOREIGN KEY (module_id) REFERENCES oracle_modules(module_id)
        )
    """)

    # ── Implementation Blueprint (client's Oracle implementation fingerprint) ──

    c.execute("""
        CREATE TABLE IF NOT EXISTS functional_areas (
            area_id TEXT PRIMARY KEY,
            area_name TEXT NOT NULL,
            module_id TEXT NOT NULL,
            is_enabled INTEGER DEFAULT 1,
            implementation_level TEXT DEFAULT 'standard',
            go_live_date TEXT,
            transaction_volume_monthly INTEGER DEFAULT 0,
            key_setups TEXT,
            notes TEXT,
            FOREIGN KEY (module_id) REFERENCES oracle_modules(module_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS opted_features (
            opted_id INTEGER PRIMARY KEY AUTOINCREMENT,
            feature_id TEXT NOT NULL,
            functional_area_id TEXT,
            enabled_date TEXT,
            is_active INTEGER DEFAULT 1,
            usage_level TEXT DEFAULT 'moderate',
            FOREIGN KEY (feature_id) REFERENCES release_features(feature_id),
            FOREIGN KEY (functional_area_id) REFERENCES functional_areas(area_id)
        )
    """)

    # ── Release Management ──

    c.execute("""
        CREATE TABLE IF NOT EXISTS releases (
            release_id TEXT PRIMARY KEY,
            release_name TEXT NOT NULL,
            release_date TEXT NOT NULL,
            feature_count INTEGER DEFAULT 0,
            status TEXT DEFAULT 'upcoming',
            notes TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS release_features (
            feature_id TEXT PRIMARY KEY,
            release_id TEXT NOT NULL,
            module_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            change_type TEXT NOT NULL,
            doc_url TEXT,
            subcategory TEXT,
            ai_classification TEXT DEFAULT 'neutral',
            impact_score REAL DEFAULT 0,
            roi_estimate REAL DEFAULT 0,
            effort_hours REAL DEFAULT 0,
            adoption_status TEXT DEFAULT 'pending',
            affected_configs TEXT,
            FOREIGN KEY (release_id) REFERENCES releases(release_id),
            FOREIGN KEY (module_id) REFERENCES oracle_modules(module_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS release_adoption (
            adoption_id INTEGER PRIMARY KEY AUTOINCREMENT,
            feature_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            decision_date TEXT,
            rationale TEXT,
            actual_effort REAL,
            actual_impact REAL,
            FOREIGN KEY (feature_id) REFERENCES release_features(feature_id)
        )
    """)

    # ── Process Intelligence ──

    c.execute("""
        CREATE TABLE IF NOT EXISTS process_transactions (
            transaction_id TEXT PRIMARY KEY,
            process_area_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            duration_seconds REAL NOT NULL,
            status TEXT NOT NULL,
            user_role_id TEXT,
            is_workaround INTEGER DEFAULT 0,
            exception_type TEXT,
            FOREIGN KEY (process_area_id) REFERENCES process_areas(process_area_id),
            FOREIGN KEY (user_role_id) REFERENCES user_roles(role_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS process_kpis (
            kpi_id INTEGER PRIMARY KEY AUTOINCREMENT,
            process_area_id TEXT NOT NULL,
            period TEXT NOT NULL,
            avg_cycle_time_hours REAL,
            exception_rate REAL,
            automation_rate REAL,
            throughput INTEGER,
            cost_per_transaction REAL,
            sla_compliance_pct REAL,
            FOREIGN KEY (process_area_id) REFERENCES process_areas(process_area_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS process_improvements (
            improvement_id TEXT PRIMARY KEY,
            process_area_id TEXT NOT NULL,
            description TEXT NOT NULL,
            improvement_type TEXT NOT NULL,
            projected_savings REAL DEFAULT 0,
            actual_savings REAL,
            status TEXT DEFAULT 'identified',
            triggered_by TEXT DEFAULT 'mining',
            identified_date TEXT,
            implemented_date TEXT,
            FOREIGN KEY (process_area_id) REFERENCES process_areas(process_area_id)
        )
    """)

    # ── Enhancement Management ──

    c.execute("""
        CREATE TABLE IF NOT EXISTS enhancements (
            enhancement_id TEXT PRIMARY KEY,
            module_id TEXT NOT NULL,
            process_area_id TEXT,
            title TEXT NOT NULL,
            description TEXT,
            requester_role TEXT,
            priority_political INTEGER DEFAULT 5,
            priority_roi REAL DEFAULT 0,
            effort_hours REAL DEFAULT 0,
            projected_annual_savings REAL DEFAULT 0,
            status TEXT DEFAULT 'backlog',
            submitted_date TEXT,
            FOREIGN KEY (module_id) REFERENCES oracle_modules(module_id),
            FOREIGN KEY (process_area_id) REFERENCES process_areas(process_area_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS enhancement_outcomes (
            outcome_id INTEGER PRIMARY KEY AUTOINCREMENT,
            enhancement_id TEXT NOT NULL,
            actual_effort REAL,
            actual_savings_annual REAL,
            adoption_rate REAL,
            user_satisfaction REAL,
            completed_date TEXT,
            FOREIGN KEY (enhancement_id) REFERENCES enhancements(enhancement_id)
        )
    """)

    # ── Predictive Models ──

    c.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            prediction_id TEXT PRIMARY KEY,
            model_type TEXT NOT NULL,
            prediction_date TEXT NOT NULL,
            target_period TEXT NOT NULL,
            predicted_value REAL NOT NULL,
            actual_value REAL,
            accuracy_score REAL,
            details_json TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS model_registry (
            model_id TEXT PRIMARY KEY,
            model_type TEXT NOT NULL,
            version TEXT NOT NULL,
            training_date TEXT,
            accuracy_metric REAL,
            drift_status TEXT DEFAULT 'stable',
            notes TEXT
        )
    """)

    # ── Decision Loop ──

    c.execute("""
        CREATE TABLE IF NOT EXISTS morning_briefs (
            brief_id TEXT PRIMARY KEY,
            brief_date TEXT NOT NULL,
            headline TEXT NOT NULL,
            summary_json TEXT,
            actions_json TEXT,
            signals_detected INTEGER DEFAULT 0,
            run_duration_seconds REAL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS decisions (
            decision_id TEXT PRIMARY KEY,
            decision_type TEXT NOT NULL,
            brief TEXT,
            recommendation TEXT,
            actual_decision TEXT,
            decision_maker TEXT,
            decision_date TEXT,
            outcome_metric TEXT,
            outcome_value REAL,
            outcome_date TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS benchmark_priors (
            prior_id INTEGER PRIMARY KEY AUTOINCREMENT,
            prior_type TEXT NOT NULL,
            module_id TEXT,
            prior_mean REAL NOT NULL,
            prior_std REAL NOT NULL,
            sample_size INTEGER DEFAULT 5,
            last_updated TEXT,
            version INTEGER DEFAULT 1
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS scrape_log (
            scrape_id INTEGER PRIMARY KEY AUTOINCREMENT,
            release_id TEXT NOT NULL,
            scrape_date TEXT NOT NULL,
            features_found INTEGER DEFAULT 0,
            areas_scraped INTEGER DEFAULT 0,
            duration_seconds REAL,
            status TEXT DEFAULT 'success',
            error_message TEXT
        )
    """)

    # ── OAC Dashboard Catalog ──

    c.execute("""
        CREATE TABLE IF NOT EXISTS oac_dashboards (
            dashboard_id TEXT PRIMARY KEY,
            instance_url TEXT NOT NULL,
            name TEXT NOT NULL,
            path TEXT NOT NULL,
            dashboard_type TEXT NOT NULL,
            cloud TEXT,
            category TEXT,
            owner TEXT,
            modified_date TEXT,
            direct_url TEXT,
            last_scraped TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS oac_canvases (
            canvas_id TEXT PRIMARY KEY,
            dashboard_id TEXT NOT NULL,
            name TEXT NOT NULL,
            position INTEGER DEFAULT 0,
            FOREIGN KEY (dashboard_id) REFERENCES oac_dashboards(dashboard_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS oac_visualizations (
            viz_id TEXT PRIMARY KEY,
            canvas_id TEXT NOT NULL,
            name TEXT NOT NULL,
            viz_type TEXT,
            FOREIGN KEY (canvas_id) REFERENCES oac_canvases(canvas_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS oac_filters (
            filter_id TEXT PRIMARY KEY,
            dashboard_id TEXT NOT NULL,
            name TEXT NOT NULL,
            FOREIGN KEY (dashboard_id) REFERENCES oac_dashboards(dashboard_id)
        )
    """)

    # ── FDI Semantic Model — Subject Areas ──
    # Subject Areas are the core of FDI's data architecture: prepackaged
    # business domains (e.g., "Financials - AP Aging") that contain
    # Logical Star Schemas (Fact + Dimension tables) and Hierarchies.

    c.execute("""
        CREATE TABLE IF NOT EXISTS oac_subject_areas (
            subject_area_id TEXT PRIMARY KEY,
            instance_url TEXT NOT NULL,
            name TEXT NOT NULL,
            cloud TEXT,
            domain TEXT,
            functional_area TEXT,
            sa_type TEXT DEFAULT 'ootb',
            last_scraped TEXT
        )
    """)

    # ── FDI Datasets — custom data objects ──
    # Datasets are user-created or uploaded data objects (spreadsheets,
    # database connections, data flows). They sit alongside Subject Areas
    # as data sources for workbooks.

    c.execute("""
        CREATE TABLE IF NOT EXISTS oac_datasets (
            dataset_id TEXT PRIMARY KEY,
            instance_url TEXT NOT NULL,
            name TEXT NOT NULL,
            owner TEXT,
            last_scraped TEXT
        )
    """)

    # ── OAC Shared Folders — catalog organization ──
    # The catalog tree structure: Shared Folders contain subfolders
    # (Oracle, CBRE Demo, PUR-Initiative, etc.) which hold workbooks.

    c.execute("""
        CREATE TABLE IF NOT EXISTS oac_folders (
            folder_id TEXT PRIMARY KEY,
            instance_url TEXT NOT NULL,
            name TEXT NOT NULL,
            parent_path TEXT,
            owner TEXT,
            modified_date TEXT,
            last_scraped TEXT
        )
    """)

    conn.commit()
    conn.close()
