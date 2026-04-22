"""
FDI Functional Area → Subject Area Mapping

Maps each activated Functional Area (the toggle in Data Configuration) to
the OOTB Subject Areas it spawns in the OAC Semantic Model.

Subject Areas follow Oracle's naming: "Cloud - Domain"
e.g., "Financials - AP Aging" belongs to Functional Area "Accounts Payable"

This mapping is based on Oracle's standard FDI documentation. One Functional
Area can produce multiple Subject Areas, each containing its own Facts,
Dimensions, Hierarchies, and KPIs.
"""

# ── Functional Area → Subject Area patterns ──
# Key: Functional Area name (as it appears in Data Configuration)
# Value: list of Subject Area name patterns (as they appear in OAC catalog)
#
# Patterns use the full SA name or a prefix that matches multiple SAs.

FUNCTIONAL_AREA_TO_SUBJECT_AREAS = {
    # ── Financial Analytics ──
    "Accounts Payable": [
        "Financials - AP Aging",
        "Financials - AP Holds",
        "Financials - AP Invoices",
        "Financials - AP Liabilities",
        "Financials - AP Payments",
        "Financials - AP Expense",
    ],
    "Accounts Receivable": [
        "Financials - AR Aging",
        "Financials - AR Adjustments",
        "Financials - AR Credit Memo Applications",
        "Financials - AR Receipts and Applications",
        "Financials - AR Revenue",
        "Financials - AR Transactions",
    ],
    "AR Unaccounted Transactions": [
        # Covered within AR Subject Areas above; no dedicated SA
    ],
    "General Ledger": [
        "Financials - GL Detail Transactions",
        "Financials - GL Balance Sheet",
        "Financials - GL Profitability",
    ],
    "GL Budgets Analysis": [
        "Financials - GL Budgets",
    ],
    "Assets": [
        "Financials - Assets Analysis",
        "Financials - Assets Transactions",
    ],
    "Employee Expense": [
        "Financials - EXM Employee Expenses",
    ],

    # ── Procurement Analytics ──
    "Procurement Spend": [
        "Procurement - Spend",
    ],
    "Purchasing": [
        "Procurement - Purchase Orders",
        "Procurement - Agreements",
        "Procurement - Receipts",
        "Procurement - Requisitions",
    ],

    # ── Project Analytics (PPM) ──
    "Project Billing": [
        "PPM - Project Invoices",
    ],
    "Project Costing": [
        "PPM - Project Costs",
        "PPM - Project Revenue",
    ],
    "Project Commitment": [
        "PPM - Project Commitments",
    ],
    "Project Control": [
        "PPM - Project Budgets",
        "PPM - Project Forecasts",
        "PPM - Project Funding",
    ],

    # ── ERP Security ──
    "Security Configuration Option": [
        "Security Assignment",
        "Security Audit History",
    ],

    # ── HCM Analytics ──
    "Absence Management": [
        "HCM - Workforce Absence Management",
    ],
    "Succession Management": [
        "HCM - Succession Management",
    ],
    "Time and Labor": [
        "HCM - Workforce Time and Labor Management",
    ],
    "Workforce Compensation": [
        "HCM - Workforce Rewards - Workforce Compensation",
    ],
    "Workforce Management": [
        "HCM - Workforce Core",
        "HCM - Workforce Gains and Losses",
    ],

    # ── Not-activated but available (for gap analysis) ──
    "Cash Management": ["Financials - Cash Management"],
    "Budgetary Control": ["Financials - Budgetary Control"],
    "Lease Accounting": ["Financials - Lease Accounting"],
    "Learning Management": ["HCM - Learning Management"],
    "Benefits": ["HCM - Benefits"],
    "Payroll Balances": ["HCM - Payroll Balances"],
    "Payroll Costing": ["HCM - Payroll Costing"],
    "Salary Basis": ["HCM - Salary Basis"],
    "Position Management": ["HCM - Position Management"],
    "Diversity Analysis": ["HCM - Diversity Analysis"],
}

# ── Platform Subject Areas (not tied to a Functional Area toggle) ──
PLATFORM_SUBJECT_AREAS = [
    "Common - Data Augmentation",
    "Common - Data Validation",
    "Common - Usage Tracking",
    "Common - Usage Tracking - Physical Query",
    "Common - Warehouse Refresh Statistics",
]


def get_functional_area_for_sa(subject_area_name):
    """Look up which Functional Area a Subject Area belongs to.

    Returns the Functional Area name, or None if it's a platform/unmatched SA.
    """
    for fa_name, sa_list in FUNCTIONAL_AREA_TO_SUBJECT_AREAS.items():
        if subject_area_name in sa_list:
            return fa_name
    return None


def get_subject_areas_for_fa(functional_area_name):
    """Get all Subject Areas spawned by a Functional Area.

    Returns a list of Subject Area names, or empty list if not found.
    """
    return FUNCTIONAL_AREA_TO_SUBJECT_AREAS.get(functional_area_name, [])


# ── Reverse index: Subject Area name → Functional Area name ──
_SA_TO_FA = {}
for _fa, _sas in FUNCTIONAL_AREA_TO_SUBJECT_AREAS.items():
    for _sa in _sas:
        _SA_TO_FA[_sa] = _fa

# ── Subject Area name → keywords for release feature matching ──
# Domain-specific keywords for each SA. A feature must mention the SA's
# specific domain (e.g., "ap aging") to match — not just the cloud prefix.
# This prevents "AP Aging" features from matching all 6 AP Subject Areas.
SA_MATCH_KEYWORDS = {
    # Financials - AP
    "Financials - AP Aging":        ["ap aging"],
    "Financials - AP Holds":        ["ap hold"],
    "Financials - AP Invoices":     ["ap invoice"],
    "Financials - AP Liabilities":  ["ap liabilit", "supplier payment days"],
    "Financials - AP Payments":     ["ap payment"],
    "Financials - AP Expense":      ["ap expense"],
    # Financials - AR
    "Financials - AR Aging":                         ["ar aging"],
    "Financials - AR Adjustments":                   ["ar adjustment"],
    "Financials - AR Credit Memo Applications":      ["ar credit memo", "credit memo application"],
    "Financials - AR Receipts and Applications":     ["ar receipt"],
    "Financials - AR Revenue":                       ["ar revenue", "ar sla revenue"],
    "Financials - AR Transactions":                  ["ar transaction"],
    # Financials - GL
    "Financials - GL Detail Transactions":  ["gl detail", "gl transaction", "subledger linkage"],
    "Financials - GL Balance Sheet":        ["gl balance sheet", "balance sheet"],
    "Financials - GL Profitability":        ["gl profitability", "gl profit"],
    "Financials - GL Budgets":              ["gl budget"],
    # Financials - Assets
    "Financials - Assets Analysis":     ["asset analysis", "assets analysis"],
    "Financials - Assets Transactions": ["asset transaction", "assets transaction", "depreciation"],
    # Financials - Other
    "Financials - EXM Employee Expenses": ["employee expense", "expense report"],
    # Procurement
    "Procurement - Spend":          ["procurement spend", "spend analysis"],
    "Procurement - Purchase Orders": ["purchase order", "po line"],
    "Procurement - Agreements":     ["procurement agreement", "blanket agreement"],
    "Procurement - Receipts":       ["procurement receipt", "receipt accounting"],
    "Procurement - Requisitions":   ["requisition"],
    # PPM
    "PPM - Project Costs":       ["project cost"],
    "PPM - Project Revenue":     ["project revenue"],
    "PPM - Project Invoices":    ["project invoice", "project billing"],
    "PPM - Project Commitments": ["project commitment"],
    "PPM - Project Budgets":     ["project budget"],
    "PPM - Project Forecasts":   ["project forecast"],
    "PPM - Project Funding":     ["project funding"],
    # HCM
    "HCM - Workforce Core":                            ["workforce core", "workforce management", "headcount"],
    "HCM - Workforce Gains and Losses":                ["workforce gain", "workforce loss", "turnover"],
    "HCM - Workforce Rewards - Workforce Compensation": ["compensation", "salary"],
    "HCM - Workforce Absence Management":              ["absence"],
    "HCM - Workforce Time and Labor Management":       ["time and labor", "time entry"],
    "HCM - Succession Management":                     ["succession"],
    # Security
    "Security Assignment":    ["security assignment", "security role"],
    "Security Audit History": ["security audit"],
}
