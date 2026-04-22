"""
FDI Recommendation Engine — Matches release features against the client's
activated FDI functional areas. Scores each feature with quantitative value
(effort, ROI, risk) and qualitative rationale.
Uses real config from data/fdi_client_config.py (scraped from live instance).
"""
import pandas as pd
from data.schema import get_db
from data.fdi_client_config import ACTIVATED_AREAS, AVAILABLE_NOT_ACTIVATED
from data.fdi_subject_area_map import (
    FUNCTIONAL_AREA_TO_SUBJECT_AREAS, SA_MATCH_KEYWORDS,
    get_functional_area_for_sa, get_subject_areas_for_fa,
)

# Build activated sets from live config data
ACTIVATED_ERP = {a["area"] for a in ACTIVATED_AREAS["ERP"]["areas"]}
ACTIVATED_HCM = {a["area"] for a in ACTIVATED_AREAS["HCM"]["areas"]}

# Build not-activated set from the Enable Features page data
NOT_ACTIVATED = set()
for section in AVAILABLE_NOT_ACTIVATED.values():
    for area in section.get("Functional Areas", []):
        NOT_ACTIVATED.add(area["name"])

# ── Keyword mapping: FDI feature text → functional areas ──
AREA_KEYWORDS = {
    # ERP activated
    "Accounts Payable": ["payable", "ap ", "ap invoice", "supplier payment", "liabilities"],
    "Accounts Receivable": ["receivable", "ar ", "ar aging", "ar transaction", "ar revenue"],
    "General Ledger": ["general ledger", "gl ", "gl segment", "gl linkage", "journal", "subledger"],
    "Assets": ["asset", "depreciation"],
    "Employee Expense": ["expense", "expenses"],
    "GL Budgets Analysis": ["budget", "budgetary"],
    "Procurement Spend": ["procurement spend", "spend"],
    "Purchasing": ["purchasing", "purchase order", "po "],
    "Project Billing": ["project billing"],
    "Project Costing": ["project cost"],
    "Project Control": ["project control"],
    "Project Commitment": ["project commitment"],
    # HCM activated
    "Absence Management": ["absence"],
    "Succession Management": ["succession"],
    "Time and Labor": ["time and labor", "time entry"],
    "Workforce Compensation": ["compensation", "salary"],
    "Workforce Management": ["workforce management", "headcount"],
    # Not activated
    "Cash Management": ["cash management", "bank statement", "bank balance", "cash transaction"],
    "Budgetary Control": ["budgetary control"],
    "Lease Accounting": ["lease accounting", "lease contract", "lease asset", "lease schedule"],
    "ERP Enterprise Contracts": ["enterprise contract", "buy side contract"],
    "ERP Spend Classification": ["spend classification"],
    "ERP Sustainability": ["sustainability", "carbon", "emission"],
    "Grants Management": ["grants", "award funding"],
    "Procurement Receipt Accounting": ["receipt accounting", "accrual balance"],
    "Project Assets": ["project asset", "capital project"],
    "Project Event": ["project event", "billing event"],
    "Project Time and Labor": ["project time"],
    "Project Labor Distribution": ["labor distribution"],
    "Receivables Aging by Accounting Date": ["aging by accounting"],
    "Configurable Account Analysis": ["configurable account", "caa"],
    "Encumbrance Accounting": ["encumbrance"],
    "Learning Management": ["learning", "course", "specialization"],
    "Learning Coldspot": ["learning coldspot"],
    "Learning Management Hours": ["learning hour", "learner hour"],
    "Benefits": ["benefits", "benefit plan"],
    "Payroll Balances": ["payroll balance"],
    "Payroll Costing": ["payroll cost", "run costing"],
    "Salary Basis": ["salary basis", "salary range"],
    "Talent Acquisition Insights": ["talent acquisition", "recruiting"],
    "Person Talent Profile Management": ["talent profile", "talent trend"],
    "Position Management": ["position management"],
    "Position Budget": ["position budget"],
    "Skills Management": ["skill", "endorsement"],
    "Profile Matching": ["profile matching"],
    "Diversity Analysis": ["diversity"],
    "People 360": ["people 360", "unified employee"],
    "Customer Collections Date Prediction": ["collections date prediction", "payment date prediction"],
    "Customer Collections Risk Prediction": ["collections risk"],
    "Supplier On-time Payments Prediction": ["supplier on-time", "on-time payment"],
    "Opportunity Marketplace - Gigs": ["opportunity marketplace", "gig"],
    "Health and Safety": ["health and safety", "safety incident"],
    "HR Help Desk": ["hr help desk", "helpdesk"],
    "Employment Contracts": ["employment contract"],
    "Seniority Dates": ["seniority"],
}

# ── Effort model: Dev → Test → Prod lifecycle ──
# Each entry: dev_hours, test_hours, prod_hours, description per phase
EFFORT_RULES = {
    "deprecation_migration": {
        "dev": 24, "test": 16, "prod": 8,
        "level": "High",
        "dev_detail": "Identify affected reports/augmentations/custom SQL, rewrite queries, update semantic model references",
        "test_detail": "Regression test all modified reports, validate data accuracy matches pre-migration, UAT sign-off",
        "prod_detail": "Deploy migrated objects, monitor pipeline for errors, validate dashboards, rollback plan on standby",
    },
    "deprecation_review": {
        "dev": 4, "test": 3, "prod": 1,
        "level": "Low",
        "dev_detail": "Impact analysis — scan custom reports and augmentations for references to deprecated objects",
        "test_detail": "Verify no custom objects reference deprecated tables, document findings",
        "prod_detail": "Confirm production is clean, file documentation",
    },
    "new_subject_area": {
        "dev": 16, "test": 12, "prod": 4,
        "level": "Medium",
        "dev_detail": "Activate functional area, configure security roles, initial data load, build 2-3 starter dashboards",
        "test_detail": "Validate data completeness and accuracy against source, test role-based access, business user UAT",
        "prod_detail": "Production activation, full data load, verify refresh pipeline, communicate to end users",
    },
    "ml_feature": {
        "dev": 8, "test": 8, "prod": 4,
        "level": "Medium",
        "dev_detail": "Enable ML model, configure prediction parameters, review model training data requirements",
        "test_detail": "Validate prediction accuracy against historical data, test integration with dashboards, user acceptance",
        "prod_detail": "Enable in production, monitor prediction quality for 2 weeks, tune thresholds",
    },
    "enhancement": {
        "dev": 2, "test": 2, "prod": 1,
        "level": "Low",
        "dev_detail": "Review new metrics/attributes in subject area, update affected workbooks to use new fields",
        "test_detail": "Validate new data populates correctly, verify existing reports unaffected",
        "prod_detail": "Refresh completes with new data, notify analytics users of new fields",
    },
    "platform_action": {
        "dev": 4, "test": 3, "prod": 1,
        "level": "Low",
        "dev_detail": "Review platform change documentation, apply configuration in sandbox, test impact",
        "test_detail": "Validate no regressions in existing functionality, test in pre-prod environment",
        "prod_detail": "Apply configuration, verify system behavior",
    },
    "platform_info": {
        "dev": 0, "test": 0, "prod": 0,
        "level": "None",
        "dev_detail": "No action required",
        "test_detail": "No action required",
        "prod_detail": "No action required",
    },
    "gap_activation": {
        "dev": 24, "test": 16, "prod": 8,
        "level": "High",
        "dev_detail": "Activate new functional area, full initial data load, configure security/roles, design and build dashboards",
        "test_detail": "Validate data against ERP/HCM source, test all security roles, business user UAT across dashboards",
        "prod_detail": "Production activation, full data load (may take 4-8 hrs), verify in refresh cycle, end-user training",
    },
}

# Annual value estimates by feature type
# Basis: analyst fully-loaded cost ~$120K/yr (~$60/hr). Time savings valued at that rate.
VALUE_RULES = {
    "deprecation_active": {"annual_value": 0, "value_type": "Risk Avoidance",
        "basis": "No positive value — this is cost avoidance. Failure to act risks broken pipelines, "
                 "stale dashboards, and 3-5x remediation cost post-deprecation."},
    "enhancement_active": {"annual_value": 15000, "value_type": "Efficiency Gain",
        "basis": "Based on 2-4 hrs/week analyst time saved by prebuilt metrics replacing manual calculations. "
                 "At $60/hr effective analyst cost × 250 hrs/yr saved = $15K. Conservative — assumes 1 analyst benefits."},
    "ml_active": {"annual_value": 50000, "value_type": "Predictive Intelligence",
        "basis": "ML predictions (e.g., collections date, supplier payment) enable proactive action. "
                 "Collections prediction improving DSO by 2 days on $100M receivables = $55K at 4% cost of capital. "
                 "Discounted to $50K for adoption ramp."},
    "gap_erp_analytics": {"annual_value": 30000, "value_type": "New Capability",
        "basis": "New functional area eliminates manual reporting currently done in Excel. "
                 "Estimated 8 hrs/week of analyst time currently spent on manual data extraction and report building. "
                 "At $60/hr × 500 hrs/yr = $30K."},
    "gap_hcm_analytics": {"annual_value": 25000, "value_type": "New Capability",
        "basis": "HR reporting currently relies on spreadsheet extracts from Fusion HCM. "
                 "Automated analytics saves ~6 hrs/week of HRBP time across the team. "
                 "At $60/hr × 400 hrs/yr = $24K, rounded to $25K."},
    "gap_ml": {"annual_value": 60000, "value_type": "Predictive Intelligence",
        "basis": "ML model for a new area (e.g., supplier payment prediction on $500M AP spend). "
                 "Early payment optimization of 0.5% on applicable spend = $60K+ annually. "
                 "Conservative — excludes soft benefits like reduced late fees."},
    "platform_deprecation": {"annual_value": 0, "value_type": "Risk Avoidance",
        "basis": "No positive value — risk avoidance. Inaction may cause service disruption."},
    "platform_enhancement": {"annual_value": 5000, "value_type": "Platform Improvement",
        "basis": "Incremental platform improvement (security, performance, UX). "
                 "Valued at ~1 hr/week admin time saved × $60/hr × 50 weeks = $3K, "
                 "plus reduced risk exposure estimated at $2K."},
}


def match_feature_to_subject_areas(title, description):
    """Match a feature to OOTB Subject Areas using domain-name matching.

    This is the primary matching path — more precise than keyword heuristics
    because it matches against actual Subject Area domain names from the
    FDI Semantic Model.

    Returns: set of matched Subject Area names (e.g., {"Financials - AP Aging"})
    """
    text = f"{title} {description}".lower()
    matched = set()
    for sa_name, keywords in SA_MATCH_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                matched.add(sa_name)
                break
    return matched


def match_feature_to_areas(title, description):
    """Match a feature to functional areas.

    Uses two-pass matching:
    1. First: match against Subject Area domain names (precise)
    2. Fallback: keyword matching against Functional Area names (broad)

    Returns: tuple of (matched_functional_areas: set, matched_subject_areas: set)
    """
    # Pass 1: Subject Area matching → derive Functional Areas
    matched_sas = match_feature_to_subject_areas(title, description)
    sa_derived_fas = set()
    for sa in matched_sas:
        fa = get_functional_area_for_sa(sa)
        if fa:
            sa_derived_fas.add(fa)

    # Pass 2: Keyword matching (catches features that don't name SAs directly)
    text = f"{title} {description}".lower()
    keyword_fas = set()
    for area, keywords in AREA_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                keyword_fas.add(area)
                break

    # Union: SA-derived FAs + keyword FAs
    all_fas = sa_derived_fas | keyword_fas
    return all_fas


def classify_recommendation(matched_areas):
    """Classify a feature based on which areas it touches vs what's activated."""
    if not matched_areas:
        return "platform"

    hits_activated = matched_areas & (ACTIVATED_ERP | ACTIVATED_HCM)
    hits_not_activated = matched_areas & NOT_ACTIVATED

    if hits_activated and not hits_not_activated:
        return "immediate_value"
    elif hits_not_activated and not hits_activated:
        return "gap_opportunity"
    elif hits_activated and hits_not_activated:
        return "immediate_value"
    else:
        return "not_applicable"


def is_deprecation(title, description):
    text = f"{title} {description}".lower()
    return any(kw in text for kw in ["deprecat", "deprecated", "planned deprecation",
                                      "no longer", "obsolete", "migration required"])


def is_action_required(title, description):
    text = f"{title} {description}".lower()
    return any(kw in text for kw in ["action required", "must ", "migration required",
                                      "scheduled for migration", "replace", "must upgrade",
                                      "required action"])


def is_ml_feature(title, description):
    text = f"{title} {description}".lower()
    return any(kw in text for kw in ["prediction", "ml ", "machine learning",
                                      "ai ", "ai-", "predictive"])


def _score_value(category, priority, deprecation, matched_areas, title, description):
    """Score effort (dev/test/prod), value, and ROI for a recommendation."""
    text = f"{title} {description}".lower()
    ml = is_ml_feature(title, description)
    hits_erp = matched_areas & ACTIVATED_ERP
    hits_hcm = matched_areas & ACTIVATED_HCM
    hits_gap = matched_areas & NOT_ACTIVATED

    # ── Select effort rule ──
    if deprecation and category == "immediate_value":
        if any(kw in text for kw in ["migration", "replace", "migrate"]):
            effort = EFFORT_RULES["deprecation_migration"]
        else:
            effort = EFFORT_RULES["deprecation_review"]
    elif category == "gap_opportunity":
        effort = EFFORT_RULES["gap_activation"]
    elif category == "immediate_value":
        if ml:
            effort = EFFORT_RULES["ml_feature"]
        elif "new" in text[:50].lower() or "additional" in text[:50].lower():
            effort = EFFORT_RULES["new_subject_area"]
        else:
            effort = EFFORT_RULES["enhancement"]
    elif category == "platform":
        if deprecation or is_action_required(title, description):
            effort = EFFORT_RULES["platform_action"]
        else:
            effort = EFFORT_RULES["platform_info"]
    else:
        effort = EFFORT_RULES["platform_info"]

    dev_hrs = effort["dev"]
    test_hrs = effort["test"]
    prod_hrs = effort["prod"]
    total_hrs = dev_hrs + test_hrs + prod_hrs

    # ── Value ──
    if deprecation and category == "immediate_value":
        value = VALUE_RULES["deprecation_active"]
    elif category == "immediate_value" and ml:
        value = VALUE_RULES["ml_active"]
    elif category == "immediate_value":
        value = VALUE_RULES["enhancement_active"]
    elif category == "gap_opportunity" and ml:
        value = VALUE_RULES["gap_ml"]
    elif category == "gap_opportunity" and hits_gap - ACTIVATED_HCM:
        value = VALUE_RULES["gap_erp_analytics"]
    elif category == "gap_opportunity":
        value = VALUE_RULES["gap_hcm_analytics"]
    elif category == "platform" and deprecation:
        value = VALUE_RULES["platform_deprecation"]
    else:
        value = VALUE_RULES["platform_enhancement"]

    # ── ROI ──
    annual = value["annual_value"]
    hourly_rate = 150
    implementation_cost = total_hrs * hourly_rate

    if total_hrs == 0 and annual > 0:
        # Zero effort + positive value = automatic benefit (e.g., platform improvement)
        roi_pct = None
        roi_category = "Auto-Benefit"
    elif total_hrs == 0:
        roi_pct = None
        roi_category = "Monitor"
    elif annual == 0 and deprecation:
        roi_pct = None
        roi_category = "Must-Do"
    elif annual > 0 and implementation_cost > 0:
        roi_pct = round((annual / implementation_cost) * 100)
        if total_hrs <= 10 and annual >= 10000:
            roi_category = "Quick Win"
        elif annual >= 30000:
            roi_category = "Strategic Investment"
        else:
            roi_category = "Incremental"
    else:
        roi_pct = None
        roi_category = "Monitor"

    # ── Who benefits ──
    if hits_erp:
        who_benefits = "Finance & Procurement teams"
    elif hits_hcm:
        who_benefits = "HR & People Analytics teams"
    elif hits_gap:
        who_benefits = "New stakeholder group (currently unserved)"
    else:
        who_benefits = "FDI platform administrators"

    return {
        "dev_hours": dev_hrs,
        "test_hours": test_hrs,
        "prod_hours": prod_hrs,
        "effort_hours": total_hrs,
        "effort_level": effort["level"],
        "dev_detail": effort["dev_detail"],
        "test_detail": effort["test_detail"],
        "prod_detail": effort["prod_detail"],
        "effort_detail": f"Dev {dev_hrs}h + Test {test_hrs}h + Prod {prod_hrs}h",
        "annual_value": annual,
        "value_type": value["value_type"],
        "value_basis": value["basis"],
        "implementation_cost": implementation_cost,
        "roi_pct": roi_pct,
        "roi_category": roi_category,
        "who_benefits": who_benefits,
    }


def _build_rationale(category, priority, deprecation, matched_areas, title, description, value_score):
    """Build HTML rationale with feature-specific reasoning. No markdown — pure HTML."""
    hits_active = matched_areas & (ACTIVATED_ERP | ACTIVATED_HCM)
    hits_gap = matched_areas & NOT_ACTIVATED
    title_lower = title.lower()
    desc_lower = description.lower()

    # Feature-specific context based on what the feature actually is
    specific_context = _get_specific_context(title_lower, desc_lower, hits_active, hits_gap)

    parts = []

    if deprecation and category == "immediate_value":
        areas_str = ", ".join(hits_active)
        parts.append(f'<b>Breaking change</b> for your active <b>{areas_str}</b> analytics.')
        parts.append(f'{specific_context}')
        parts.append(f'<br><span style="color:#DC2626;"><b>Risk of inaction:</b> '
                     f'Reports, dashboards, and augmentations referencing these objects will break '
                     f'after Oracle removes them. Repairing after the fact costs 3-5x more than proactive migration.</span>')
    elif category == "immediate_value":
        areas_str = ", ".join(hits_active)
        parts.append(f'<b>Direct enhancement</b> to your active <b>{areas_str}</b> analytics.')
        parts.append(f'{specific_context}')
    elif category == "gap_opportunity":
        gap_str = ", ".join(hits_gap)
        parts.append(f'<b>New capability</b> — <b>{gap_str}</b> is available but not activated.')
        parts.append(f'{specific_context}')
    elif category == "platform":
        if deprecation:
            parts.append(f'<b>Platform deprecation</b> — may affect customizations or integrations.')
            parts.append(f'{specific_context}')
        else:
            parts.append(f'<b>Platform improvement</b> — enhances FDI capabilities.')

    parts.append(f'<br><b>Benefits:</b> {value_score["who_benefits"]}')

    return " ".join(parts)


def _get_specific_context(title_lower, desc_lower, hits_active, hits_gap):
    """Generate feature-specific context instead of generic boilerplate."""

    # AR Aging
    if "ar aging" in title_lower:
        return ('Six AR Aging tables are being removed. If you have custom reports or augmentations '
                'that query DW_AR_AGING_* tables, they must be migrated to the replacement tables '
                'before the deprecation date. Your AR analytics (aging analysis, collections dashboards) '
                'are directly impacted.')

    # AR Revenue
    if "ar revenue" in title_lower:
        return ('DW_AR_SLA_REVENUE_AGG_CF is being replaced by DW_AR_ACC_UNACC_REVENUE_CF. '
                'Any custom revenue recognition reports built on the old table need to be repointed. '
                'This affects revenue waterfall and recognition timing analytics.')

    # GL Segment
    if "gl segment" in title_lower:
        return ('DW_GL_SEGMENT_D_TL is being replaced by segment-specific tables (DW_GL_SEGMENT1..10_D_TL). '
                'Any custom reports using the consolidated segment table need to reference the new '
                'individual segment tables. Affects chart of accounts reporting and segment-based analysis.')

    # GL Linkage
    if "gl linkage" in title_lower:
        return ('DW_GL_SLA_SUBLEDGER_LINKAGE_G is no longer populated. '
                'If you use subledger-to-GL drill-through in custom reports, '
                'you need an alternative approach. Impacts audit trail and reconciliation workflows.')

    # Enterprise Calendar
    if "enterprise calendar" in title_lower or "calendar option" in title_lower:
        return ('The Gregorian calendar option on Reporting Configuration is being removed. '
                'If your instance uses the Enterprise Calendar with Gregorian, you must migrate to '
                'a fiscal calendar before the deprecation. Affects all period-based reporting.')

    # Column deprecated / assets
    if "column" in title_lower and "deprecat" in title_lower:
        return ('Specific columns in warehouse tables are being removed. '
                'Custom reports or augmentations referencing these columns will fail. '
                'Run an impact scan across your semantic model extensions and custom SQL views.')

    # Receiving tables
    if "receiving" in title_lower:
        return ('Receiving tables in Inventory Management functional area are being replaced. '
                'If you use receipt-based analytics, migrate to the new Receipts functional area.')

    # Enhanced subject areas (AP specific)
    if "enhanced subject" in title_lower and hits_active & {"Accounts Payable"}:
        return ('New AP Supplier Payment Days metric added — shows average days to fully pay '
                'supplier invoices at an aggregated level. Enables payment terms compliance analysis '
                'and supplier negotiation insights that previously required manual calculation.')

    # AR functional area changes
    if "accounts receivable" in title_lower and "change" in title_lower:
        return ('Starting this release, AR Transactions and AR Revenue subject areas show both '
                'accounted AND unaccounted transactions. If your dashboards assume only accounted data, '
                'add the Accounted Indicator filter to maintain current behavior. New capability: '
                'visibility into unaccounted items for faster close cycle analysis.')

    # Prebuilt analyses updates
    if "prebuilt" in title_lower or "usage tracking" in title_lower:
        return ('Oracle has updated prebuilt dashboards and analyses. '
                'Review changes against your customized versions to pick up improvements '
                'without overwriting your modifications. May resolve known visualization issues.')

    # Learning
    if "learning" in title_lower:
        return ('Learning Management analytics provides insights into training completion, '
                'skills development, and compliance. With 5 HCM areas already active, '
                'adding Learning would complete the workforce development analytics picture. '
                'Particularly relevant for compliance-driven training tracking.')

    # Sandbox / semantic model
    if "sandbox" in title_lower or "semantic model" in title_lower:
        return ('The Branch framework for semantic model extensions is being replaced by the '
                'Sandbox framework. If you have custom semantic model extensions, plan the migration '
                'before the Branch framework is removed. Affects all custom subject area modifications.')

    # Security / access control
    if "security" in title_lower or "access control" in title_lower:
        return ('New security configuration options improve access governance. '
                'Review against your current role-based access setup.')

    # Wallet rotation
    if "wallet" in title_lower:
        return ('Automatic wallet rotation enhances security of the Autonomous AI Lakehouse connection. '
                'Verify your integration scripts handle wallet refreshes gracefully.')

    # Data augmentation / refresh
    if "augmentation" in title_lower or "refresh" in title_lower:
        return ('Enhanced data pipeline capabilities — may improve refresh performance '
                'or enable new data integration patterns for your augmentations.')

    # Connectors / sharing
    if "share" in title_lower or "connector" in title_lower or "content-sharing" in title_lower:
        return ('New data sharing or integration capability. Evaluate whether this enables '
                'a use case your analytics team has been requesting.')

    # Generic fallback — but still better than the old boilerplate
    if hits_active:
        areas = ", ".join(hits_active)
        return (f'Review this feature against your {areas} analytics configuration. '
                f'Assess whether it adds new metrics, changes existing behavior, or requires action.')
    elif hits_gap:
        areas = ", ".join(hits_gap)
        return (f'{areas} analytics would extend your FDI coverage to an area '
                f'currently outside your reporting scope.')
    else:
        return 'Review this platform update for potential impact on your FDI instance configuration.'


def _get_impacted_dashboards(matched_sas, matched_areas):
    """Find OAC dashboards impacted by a feature's matched Subject Areas / Functional Areas.

    Queries the oac_dashboards table for prebuilt dashboards whose name
    overlaps with the matched functional areas or subject area domains.
    Returns a comma-separated string of dashboard names.
    """
    if not matched_sas and not matched_areas:
        return ""

    conn = get_db()
    try:
        dashboards = pd.read_sql_query(
            "SELECT name, cloud, category FROM oac_dashboards WHERE dashboard_type = 'prebuilt'",
            conn
        )
    except Exception:
        return ""
    finally:
        conn.close()

    if dashboards.empty:
        return ""

    # Build search terms from matched areas and SA domains
    search_terms = set()
    for fa in matched_areas:
        # "Accounts Payable" → search for "payable", "accounts payable", "ap"
        search_terms.add(fa.lower())
        for word in fa.lower().split():
            if len(word) > 3:
                search_terms.add(word)

    for sa in matched_sas:
        # "Financials - AP Aging" → search for "ap aging", "ap", "aging"
        if " - " in sa:
            domain = sa.split(" - ", 1)[1].lower()
            search_terms.add(domain)
            for word in domain.split():
                if len(word) > 2:
                    search_terms.add(word)

    # Match dashboards
    hits = set()
    for _, db in dashboards.iterrows():
        db_name_lower = db["name"].lower()
        for term in search_terms:
            if term in db_name_lower:
                hits.add(db["name"])
                break

    return ", ".join(sorted(hits))


def compute_value_portfolio(rec_df, discount_rate=0.08, years=3, ramp_months=6):
    """Compute the full value portfolio: multi-year NPV, payback, and investment summary.

    Args:
        rec_df: DataFrame from generate_fdi_recommendations
        discount_rate: annual discount rate for NPV (default 8%)
        years: projection horizon (default 3)
        ramp_months: months to full adoption in year 1 (default 6)

    Returns a dict with portfolio-level metrics.
    """
    if rec_df.empty:
        return {}

    actionable = rec_df[rec_df['priority'].isin(['critical', 'high', 'medium'])]
    total_annual = actionable['annual_value'].sum()
    total_cost = actionable['implementation_cost'].sum()
    total_effort = actionable['effort_hours'].sum()

    # Year 1: ramp-up reduces value capture
    # First `ramp_months` at 50% adoption, rest at 100%
    ramp_fraction = ramp_months / 12
    year1_value = total_annual * (ramp_fraction * 0.5 + (1 - ramp_fraction) * 1.0)

    # Multi-year projection with discount
    yearly_values = []
    cumulative = -total_cost  # Start with implementation investment
    payback_year = None

    for yr in range(1, years + 1):
        gross = year1_value if yr == 1 else total_annual
        discounted = gross / ((1 + discount_rate) ** yr)
        cumulative += discounted
        yearly_values.append({
            "year": yr,
            "gross_value": round(gross),
            "discounted_value": round(discounted),
            "cumulative_npv": round(cumulative),
        })
        if payback_year is None and cumulative >= 0:
            payback_year = yr

    npv_3yr = sum(v["discounted_value"] for v in yearly_values) - total_cost

    # Risk-adjusted value: deprecations are must-do (value = avoided loss)
    deprecation_cost_avoided = len(actionable[actionable['is_deprecation']]) * 15000
    # Conservative: remediation post-deprecation costs 3-5x the proactive cost
    deprecation_features = actionable[actionable['is_deprecation']]
    remediation_risk = deprecation_features['implementation_cost'].sum() * 4

    # By category breakdown
    by_roi = actionable.groupby('roi_category').agg(
        count=('title', 'count'),
        value=('annual_value', 'sum'),
        cost=('implementation_cost', 'sum'),
    ).to_dict('index')

    return {
        "total_annual_value": round(total_annual),
        "total_implementation_cost": round(total_cost),
        "total_effort_hours": round(total_effort),
        "year1_value": round(year1_value),
        "npv_3yr": round(npv_3yr),
        "payback_year": payback_year,
        "yearly_projection": yearly_values,
        "roi_multiple": round(npv_3yr / total_cost, 1) if total_cost > 0 else None,
        "deprecation_cost_avoided": deprecation_cost_avoided,
        "remediation_risk": round(remediation_risk),
        "by_roi_category": by_roi,
        "discount_rate": discount_rate,
        "ramp_months": ramp_months,
        "features_actionable": len(actionable),
        "features_total": len(rec_df),
    }


def generate_fdi_recommendations(release_id):
    """Generate scored recommendations for FDI features in a release."""
    conn = get_db()
    features = pd.read_sql_query("""
        SELECT feature_id, title, description, subcategory, change_type, doc_url
        FROM release_features
        WHERE release_id = ? AND module_id = 'mod_fdi'
        ORDER BY subcategory, title
    """, conn, params=[release_id])
    conn.close()

    if features.empty:
        return {"features": pd.DataFrame(), "summary": {}}

    recommendations = []
    for _, feat in features.iterrows():
        matched = match_feature_to_areas(feat['title'], feat['description'])
        matched_sas = match_feature_to_subject_areas(feat['title'], feat['description'])
        category = classify_recommendation(matched)
        deprecation = is_deprecation(feat['title'], feat['description'])
        action_req = is_action_required(feat['title'], feat['description'])

        # Priority
        if deprecation and category == "immediate_value":
            priority = "critical"
        elif action_req and category == "immediate_value":
            priority = "high"
        elif category == "immediate_value" and not deprecation:
            priority = "high"
        elif category == "gap_opportunity":
            priority = "medium"
        elif category == "platform":
            priority = "medium" if action_req or deprecation else "low"
        else:
            priority = "low"

        # Score value & effort
        value_score = _score_value(category, priority, deprecation, matched,
                                    feat['title'], feat['description'])

        # Build rationale
        rationale = _build_rationale(category, priority, deprecation, matched,
                                      feat['title'], feat['description'], value_score)

        # Dashboards impacted by this feature's Subject Areas
        impacted_dashboards = _get_impacted_dashboards(matched_sas, matched)

        recommendations.append({
            "feature_id": feat['feature_id'],
            "title": feat['title'],
            "subcategory": feat['subcategory'] or "General",
            "doc_url": feat['doc_url'],
            "matched_areas": ", ".join(matched) if matched else "Platform",
            "matched_subject_areas": ", ".join(sorted(matched_sas)) if matched_sas else "",
            "category": category,
            "priority": priority,
            "is_deprecation": deprecation,
            "action_required": action_req,
            "rationale": rationale,
            # Effort breakdown
            "dev_hours": value_score["dev_hours"],
            "test_hours": value_score["test_hours"],
            "prod_hours": value_score["prod_hours"],
            "effort_hours": value_score["effort_hours"],
            "effort_level": value_score["effort_level"],
            "effort_detail": value_score["effort_detail"],
            "dev_detail": value_score["dev_detail"],
            "test_detail": value_score["test_detail"],
            "prod_detail": value_score["prod_detail"],
            # Value
            "annual_value": value_score["annual_value"],
            "value_type": value_score["value_type"],
            "value_basis": value_score["value_basis"],
            "implementation_cost": value_score["implementation_cost"],
            "roi_pct": value_score["roi_pct"],
            "roi_category": value_score["roi_category"],
            "who_benefits": value_score["who_benefits"],
            # Dashboard impact
            "impacted_dashboards": impacted_dashboards,
            "dashboard_count": len(impacted_dashboards.split(", ")) if impacted_dashboards else 0,
        })

    rec_df = pd.DataFrame(recommendations)

    # Summary with totals
    total_value = rec_df[rec_df['priority'].isin(['critical', 'high', 'medium'])]['annual_value'].sum()
    total_effort = rec_df[rec_df['priority'].isin(['critical', 'high', 'medium'])]['effort_hours'].sum()

    summary = {
        "total": len(rec_df),
        "critical": len(rec_df[rec_df['priority'] == 'critical']),
        "high": len(rec_df[rec_df['priority'] == 'high']),
        "medium": len(rec_df[rec_df['priority'] == 'medium']),
        "low": len(rec_df[rec_df['priority'] == 'low']),
        "immediate_value": len(rec_df[rec_df['category'] == 'immediate_value']),
        "gap_opportunity": len(rec_df[rec_df['category'] == 'gap_opportunity']),
        "deprecations": len(rec_df[rec_df['is_deprecation']]),
        "action_required": len(rec_df[rec_df['action_required']]),
        "total_annual_value": total_value,
        "total_effort_hours": total_effort,
        "total_implementation_cost": total_effort * 150,
        "quick_wins": len(rec_df[rec_df['roi_category'] == 'Quick Win']),
        "must_do": len(rec_df[rec_df['roi_category'] == 'Must-Do']),
        "strategic": len(rec_df[rec_df['roi_category'] == 'Strategic Investment']),
    }

    return {"features": rec_df, "summary": summary}
