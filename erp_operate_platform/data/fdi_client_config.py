"""
FDI Client Configuration — template for activated functional areas and
available-but-not-activated features.

Instance-specific fields (instance_id, region, url, pipeline_schedule,
go_live, last_updated, admin) are populated at runtime by the OAC scraper
(`engines/oac_scraper.py`) against the client's FDI instance. The values
below are left empty so a fresh deploy shows an explicit empty state until
the first scrape completes.

The functional-area lists are Oracle FDI product catalog entries (not
client-specific) and are used by the recommender to classify release
features as activated / not-activated.
"""

INSTANCE_INFO = {
    "instance_id": "",
    "region": "",
    "url": "",
    "pipeline_schedule": "",
}

# ── Activated functional areas (populated from Data Configuration page) ──
ACTIVATED_AREAS = {
    "ERP": {
        "pillar": "Enterprise Resource Planning",
        "go_live": "",
        "last_updated": "",
        "admin": "",
        "areas": [
            {"offering": "Financial Analytics", "area": "AR Unaccounted Transactions", "activated": ""},
            {"offering": "Financial Analytics", "area": "Accounts Payable", "activated": ""},
            {"offering": "Financial Analytics", "area": "Accounts Receivable", "activated": ""},
            {"offering": "Financial Analytics", "area": "Assets", "activated": ""},
            {"offering": "Financial Analytics", "area": "Employee Expense", "activated": ""},
            {"offering": "Financial Analytics", "area": "GL Budgets Analysis", "activated": ""},
            {"offering": "Financial Analytics", "area": "General Ledger", "activated": ""},
            {"offering": "Procurement Analytics", "area": "Procurement Spend", "activated": ""},
            {"offering": "Procurement Analytics", "area": "Purchasing", "activated": ""},
            {"offering": "Project Analytics", "area": "Project Billing", "activated": ""},
            {"offering": "Project Analytics", "area": "Project Commitment", "activated": ""},
            {"offering": "Project Analytics", "area": "Project Control", "activated": ""},
            {"offering": "Project Analytics", "area": "Project Costing", "activated": ""},
            {"offering": "ERP Security", "area": "Security Configuration Option", "activated": ""},
        ],
    },
    "HCM": {
        "pillar": "Human Capital Management",
        "go_live": "",
        "last_updated": "",
        "admin": "",
        "areas": [
            {"offering": "HCM Analytics", "area": "Absence Management", "activated": ""},
            {"offering": "HCM Analytics", "area": "Succession Management", "activated": ""},
            {"offering": "HCM Analytics", "area": "Time and Labor", "activated": ""},
            {"offering": "HCM Analytics", "area": "Workforce Compensation", "activated": ""},
            {"offering": "HCM Analytics", "area": "Workforce Management", "activated": ""},
        ],
    },
}

# ── Available but NOT activated functional areas (from Enable Features page) ──
# These are features the client COULD enable but hasn't
AVAILABLE_NOT_ACTIVATED = {
    "Preview Features": {
        "Functional Areas": [
            {"name": "Benefits", "description": "HCM Benefits Analytics — employee benefits program insights"},
            {"name": "Budgetary Control", "description": "Analyze Budgetary Control Balances and Transactions"},
            {"name": "Cash Management", "description": "Bank statement balances and transactions analysis"},
            {"name": "Employment Contracts", "description": "Employment contract types, dates, durations, renewals, statuses"},
            {"name": "ERP Agreement/PO Change Orders", "description": "Change order history and attribute change analysis"},
            {"name": "ERP Enterprise Contracts", "description": "Buy-side contract headers, lines, terms, fulfillment"},
            {"name": "ERP Enterprise Contracts - Parties", "description": "Contract parties and party contact details"},
            {"name": "ERP Spend Classification", "description": "Spend classification attributes in Spend, Requisitions, POs"},
            {"name": "ERP Sustainability", "description": "Sustainability impact events and carbon reporting"},
            {"name": "Grants Management", "description": "Grants awards funding analysis"},
            {"name": "Health and Safety", "description": "Safety incidents details"},
            {"name": "HR Help Desk", "description": "HR Helpdesk subject area"},
            {"name": "Learning Coldspot", "description": "Learning items for skills required by Model Profile"},
            {"name": "Learning Management Hours", "description": "Hours spent by learners in enrollments"},
            {"name": "Lease Accounting", "description": "Lease contracts, assets, schedules, options, payments, accounting"},
            {"name": "Opportunity Marketplace - Gigs", "description": "HCM Opportunity Marketplace Gigs"},
            {"name": "Person Talent Profile Management", "description": "Talent Profile Trends"},
            {"name": "Position Budget", "description": "Position Budgeting data model"},
            {"name": "Position Hierarchy", "description": "HCM Parent Position Hierarchy"},
            {"name": "Procurement Receipt Accounting", "description": "Receipt Accounting from POs and Receipts"},
            {"name": "Project Assets", "description": "Capital project reporting"},
            {"name": "Project Event", "description": "Project billing events analysis"},
            {"name": "Project Labor Distribution", "description": "Project labor schedules and distribution costs"},
            {"name": "Project Time and Labor", "description": "Project-based time entries"},
            {"name": "Receivables Aging by Accounting Date", "description": "AR Aging snapshots by accounting date"},
            {"name": "Salary Basis Snapshots", "description": "Salary basis components — simple, incremental, pay rates"},
            {"name": "Seniority Dates", "description": "V3 seniority dates reporting"},
            {"name": "Skills Management", "description": "Skills and endorsements from Skill Center"},
            {"name": "Talent Acquisition Insights", "description": "Talent Acquisition augmentation details"},
        ],
        "Connectors": [
            "Avianis", "AWS S3", "Azure SQL", "Azure Storage",
            "DA Script Test Data Files", "DataVerse",
            "EPM Financial Close", "EPM Planning & Budgeting", "EPM Profitability",
            "Fusion Augmentations", "Fusion Supply Chain Planning",
            "MongoDB", "MySQL Cloud", "MySQL On-Prem",
            "Oracle Autonomous Database (5 slots)",
            "Oracle E-Business Suite On-Prem", "Oracle Eloqua",
            "Oracle EDM Cloud", "Oracle EPM (3 types)",
            "Oracle JD Edwards On-Prem", "Oracle JDBC (5 slots)",
            "Oracle Object Storage Targets",
            "Oracle PeopleSoft On-Prem (4 types)",
            "Oracle Transportation Management",
            "QuickBooks Online", "Remote Agent",
            "SAP Concur", "SFTP", "Snowflake", "SQL Server", "Taleo",
        ],
        "Application Settings": [
            "AI Concierge", "Application Bundle", "Bundle Repository",
            "DA Scripts Interactive Mode", "Data Share",
        ],
        "Pipeline Features": [
            "Allow more data extract for GL Account",
            "Data Refresh Estimate",
            "Disable HCM Data Consistencies and Logging",
            "Enable Submitted Agreements in Purchasing",
            "Enable Submitted Purchase Orders in Purchasing",
            "Frequent Data Refresh V2",
            "Functional Area Schedule Override",
            "GL Unposted Journals",
            "Prioritized Refresh",
        ],
    },
    "Generally Available Features": {
        "Functional Areas": [
            {"name": "Customer Collections Date Prediction", "description": "ML predicts expected payment date for open invoices"},
            {"name": "Customer Collections Risk Prediction", "description": "ML collections risk prediction for open AR invoices"},
            {"name": "Diversity Analysis", "description": "Diversity Analysis offering"},
            {"name": "Learning Management", "description": "Learning Management subject area"},
            {"name": "Payroll Balances", "description": "Person-level payroll balances and cumulative values"},
            {"name": "Payroll Costing", "description": "Run costing and costing of payment at person level"},
            {"name": "Position Management", "description": "Report on all organization positions"},
            {"name": "Profile Matching", "description": "HCM Profile matching subject area"},
            {"name": "Project Invoices Prior to Acceptance", "description": "Include pre-acceptance invoices in Project Invoices"},
            {"name": "Salary Basis", "description": "Salary Basis functional area (40 orgs, up to 1M records)"},
            {"name": "Supplier On-time Payments Prediction", "description": "ML supplier on-time payments prediction for open AP invoices"},
            {"name": "Time and Labor", "description": "Time & Labor functional area (30 orgs, up to 30M records)"},
        ],
        "Connectors": [
            "Oracle BI Publisher", "Shopify (3 connections)",
        ],
        "Pipeline Features": [
            "Configurable Account Analysis (CAA)",
            "Enable Custom Accounting Codes for Project Costing",
            "Encumbrance Accounting",
            "People 360",
            "Reset and Reload the Data Source",
            "Reset Data Warehouse",
            "Scheduled Data Reload",
            "SME Options for Data Augmentation",
        ],
    },
}
