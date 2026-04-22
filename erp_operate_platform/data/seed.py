"""
Seed Data — ERP Operate Decision Loop.
Real Oracle Cloud release features (25A-25C) plus simulated process transactions,
KPIs, enhancements, predictions, and decision loop data for demo.
25D+ features are scraped live from Oracle docs via engines/oracle_scraper.py.
"""
import random
import json
import uuid
from datetime import datetime, timedelta
from data.schema import get_db, init_db, DB_PATH

random.seed(42)

# ══════════════════════════════════════════════════════════════
# REFERENCE DATA
# ══════════════════════════════════════════════════════════════

ORACLE_MODULES = [
    ("mod_fin", "Financials", "core", "high", 35, 1800000),
    ("mod_proc", "Procurement", "core", "high", 28, 950000),
    ("mod_scm", "Supply Chain Management", "core", "medium", 15, 620000),
    ("mod_hcm", "Human Capital Management", "core", "high", 22, 1200000),
    ("mod_ppm", "Project Management", "extended", "medium", 8, 280000),
    ("mod_epm", "Enterprise Performance Management", "extended", "medium", 12, 180000),
    ("mod_fdi", "Fusion Data Intelligence", "analytics", "medium", 5, 0),
    ("mod_tech", "Common Technologies", "platform", "high", 0, 0),
]

PROCESS_AREAS = [
    # (id, name, module, owner_role, monthly_volume, avg_cycle_hrs, target_cycle_hrs, automation_rate)
    ("pa_ap", "Accounts Payable", "mod_fin", "AP Manager", 36000, 48.0, 24.0, 0.62),
    ("pa_ar", "Accounts Receivable", "mod_fin", "AR Manager", 28000, 36.0, 18.0, 0.55),
    ("pa_gl", "General Ledger / Close", "mod_fin", "Controller", 4500, 120.0, 72.0, 0.40),
    ("pa_fa", "Fixed Assets", "mod_fin", "FA Analyst", 2200, 24.0, 12.0, 0.35),
    ("pa_cm", "Cash Management", "mod_fin", "Treasury Analyst", 8500, 8.0, 4.0, 0.70),
    ("pa_exp", "Expense Management", "mod_fin", "Expense Admin", 12000, 72.0, 36.0, 0.45),
    ("pa_tax", "Tax Compliance", "mod_fin", "Tax Manager", 3500, 96.0, 48.0, 0.30),
    ("pa_ic", "Intercompany", "mod_fin", "IC Accountant", 6000, 48.0, 24.0, 0.38),
    ("pa_po", "Purchase Orders", "mod_proc", "Procurement Manager", 18000, 36.0, 12.0, 0.58),
    ("pa_req", "Requisitions", "mod_proc", "Procurement Buyer", 22000, 24.0, 8.0, 0.65),
    ("pa_sourcing", "Sourcing & Negotiations", "mod_proc", "Sourcing Lead", 800, 240.0, 120.0, 0.25),
    ("pa_supplier", "Supplier Management", "mod_proc", "Supplier Admin", 1500, 48.0, 24.0, 0.42),
    ("pa_payroll", "Payroll Processing", "mod_hcm", "Payroll Manager", 42000, 72.0, 36.0, 0.68),
    ("pa_benefits", "Benefits Administration", "mod_hcm", "Benefits Admin", 8000, 96.0, 48.0, 0.50),
    ("pa_budgeting", "Planning & Budgeting", "mod_epm", "Budget Analyst", 1200, 168.0, 96.0, 0.20),
]

USER_ROLES = [
    ("role_ap_clerk", "AP Clerk", "mod_fin", 85, 120),
    ("role_ar_analyst", "AR Analyst", "mod_fin", 45, 90),
    ("role_gl_acct", "GL Accountant", "mod_fin", 35, 60),
    ("role_controller", "Controller", "mod_fin", 18, 25),
    ("role_fa_analyst", "Fixed Asset Analyst", "mod_fin", 12, 40),
    ("role_treasury", "Treasury Analyst", "mod_fin", 8, 55),
    ("role_expense_admin", "Expense Administrator", "mod_fin", 6, 30),
    ("role_tax_mgr", "Tax Manager", "mod_fin", 4, 20),
    ("role_proc_buyer", "Procurement Buyer", "mod_proc", 42, 85),
    ("role_proc_mgr", "Procurement Manager", "mod_proc", 12, 35),
    ("role_sourcing", "Sourcing Specialist", "mod_proc", 8, 15),
    ("role_supplier_admin", "Supplier Administrator", "mod_proc", 6, 25),
    ("role_payroll", "Payroll Specialist", "mod_hcm", 28, 150),
    ("role_benefits", "Benefits Administrator", "mod_hcm", 10, 40),
    ("role_budget_analyst", "Budget Analyst", "mod_epm", 15, 20),
    ("role_fin_mgr", "Finance Manager", "mod_fin", 22, 15),
]

# ══════════════════════════════════════════════════════════════
# REAL ORACLE RELEASE FEATURES — from docs.oracle.com
# ══════════════════════════════════════════════════════════════

# Format: (feature_id, release, module, title, change_type, description)
REAL_FEATURES = [
    # ── 25A Financials (37 features) ──
    ("f25a_fin_01", "25A", "mod_fin", "Redwood: Manage Collaboration Messaging Documents Using a Redwood Page", "enhanced", "Modernized UI for B2B messaging document management"),
    ("f25a_fin_02", "25A", "mod_fin", "Redwood: Use Redwood-Style Notifications for Unsent Attachments", "enhanced", "Improved notification UX for collaboration messaging"),
    ("f25a_fin_03", "25A", "mod_fin", "Send B2B Messages to Trading Partners in Real Time Using REST API", "new", "Real-time B2B integration capability via REST resource"),
    ("f25a_fin_04", "25A", "mod_fin", "IDR Adaptive Learning for India HSN Codes", "enhanced", "AI-powered adaptive learning for Indian tax code classification"),
    ("f25a_fin_05", "25A", "mod_fin", "US 1099 Electronic and Forms Reporting Changes for Tax Year 2024", "regulatory", "Mandatory regulatory update for US 1099 compliance"),
    ("f25a_fin_06", "25A", "mod_fin", "IDR Adaptive Learning for Supplier Corrections", "enhanced", "ML-based supplier data correction in invoice processing"),
    ("f25a_fin_07", "25A", "mod_fin", "Lease Liability for Foreign Currency Migrated Leases", "new", "Foreign currency support for lease liability migration"),
    ("f25a_fin_08", "25A", "mod_fin", "Lease Migration with Gross Right-of-Use Asset and Accumulated Amortization", "enhanced", "Enhanced lease migration for ROU assets"),
    ("f25a_fin_09", "25A", "mod_fin", "Property Subleases Import", "new", "Bulk import capability for property subleases"),
    ("f25a_fin_10", "25A", "mod_fin", "Lease Amortization Schedules Extract", "new", "Extract amortization schedule data for external reporting"),
    ("f25a_fin_11", "25A", "mod_fin", "Account Code Combination Import for Lease Payments and Options", "enhanced", "Streamlined lease payment account setup"),
    ("f25a_fin_12", "25A", "mod_fin", "Extended Precision for Discount Rates", "enhanced", "Higher precision for lease discount rate calculations"),
    ("f25a_fin_13", "25A", "mod_fin", "Lease Name Update in Lease Amendments", "enhanced", "Allow lease name changes during amendments"),
    ("f25a_fin_14", "25A", "mod_fin", "Expense Receipt Capture and Matching Using Document IO for Touchless Expenses with J.P. Morgan", "new", "AI-powered receipt capture for primary bank corporate card touchless expense processing"),
    ("f25a_fin_15", "25A", "mod_fin", "Automatic Adjustments to Underpayments During Lockbox Processing", "enhanced", "Automated handling of underpayment scenarios in lockbox"),
    ("f25a_fin_16", "25A", "mod_fin", "Cash Receipt Descriptive Flexfields Upload Using Create Receipts ADFdi", "enhanced", "DFF support in cash receipt spreadsheet upload"),
    ("f25a_fin_17", "25A", "mod_fin", "Additional Options for Receivables Transaction Review and Control", "enhanced", "Expanded AR transaction review capabilities"),
    ("f25a_fin_18", "25A", "mod_fin", "Joint Venture Invoices and Journal Entries for Selected Joint Ventures and Legal Entity", "enhanced", "Scoped JV invoice and journal processing"),
    ("f25a_fin_19", "25A", "mod_fin", "Descriptive Flexfields in Joint Venture Management", "new", "DFF extensibility for joint venture management"),
    ("f25a_fin_20", "25A", "mod_fin", "Joint Venture System Options Usability Improvements", "enhanced", "Simplified JV configuration"),
    ("f25a_fin_21", "25A", "mod_fin", "Extreme Scale and Monitor for Accounting Hub Import Using REST API", "enhanced", "Performance optimization for high-volume accounting hub imports"),
    ("f25a_fin_22", "25A", "mod_fin", "Automatic Preparation for Large Volume Transactions", "enhanced", "Automated prep for bulk transaction processing"),
    ("f25a_fin_23", "25A", "mod_fin", "Organization Specific Rate Type for Batch-Based Intercompany Transactions", "new", "Org-specific FX rate types for intercompany accounting"),
    ("f25a_fin_24", "25A", "mod_fin", "Shipping Transactions with External Fiscal Document Generation for Brazil", "regulatory", "Brazil fiscal compliance for shipping transactions"),
    ("f25a_fin_25", "25A", "mod_fin", "Third-Party Supplier Payments for Brazilian Collection Documents", "regulatory", "Brazil payment compliance for collection documents"),
    ("f25a_fin_26", "25A", "mod_fin", "Legislative Update for Norway SAF-T", "regulatory", "Norway standard audit file compliance update"),
    ("f25a_fin_27", "25A", "mod_fin", "First-Party Tax Registration Number Defaulting on Payables Invoices for India", "regulatory", "India GST compliance for payables"),
    ("f25a_fin_28", "25A", "mod_fin", "Automatic Adjustments to Underpayments During Zengin Lockbox Processing", "enhanced", "Japan Zengin lockbox underpayment automation"),
    ("f25a_fin_29", "25A", "mod_fin", "Service Excellence Continuing Investments", "enhanced", "Platform performance and stability improvements"),
    ("f25a_fin_30", "25A", "mod_fin", "Data Model Update: Automated Intercompany Cross Charge of Payables Invoices", "enhanced", "Data model changes for automated IC cross charges"),

    # ── 25A Procurement (key features from 39 total) ──
    ("f25a_proc_01", "25A", "mod_proc", "Redwood: Manage Purchase Orders", "enhanced", "Full Redwood UI for purchase order management"),
    ("f25a_proc_02", "25A", "mod_proc", "Redwood: Create and Edit Purchase Orders", "enhanced", "Redwood-native PO creation and editing experience"),
    ("f25a_proc_03", "25A", "mod_proc", "View Purchase Order Highlights Generated by AI in Approval Notifications", "new", "AI-generated PO highlights surfaced in approval workflows"),
    ("f25a_proc_04", "25A", "mod_proc", "Specify a Start Date for Blanket Purchase Agreement Lines", "enhanced", "Date control for blanket agreement line activation"),
    ("f25a_proc_05", "25A", "mod_proc", "Add Requirements with Generative AI", "new", "GenAI-powered requirement generation for sourcing events"),
    ("f25a_proc_06", "25A", "mod_proc", "Enable Generative AI for Buyers and Team Members for Negotiation Messaging", "new", "GenAI-assisted negotiation communication for buyers"),
    ("f25a_proc_07", "25A", "mod_proc", "Enable Generative AI for Suppliers for Negotiation Messaging", "new", "GenAI-assisted negotiation communication for suppliers"),
    ("f25a_proc_08", "25A", "mod_proc", "Redwood: Improve Qualification Results with Supplier Action Plans", "enhanced", "Redwood supplier qualification management"),
    ("f25a_proc_09", "25A", "mod_proc", "Approve Batches Automatically After Classification", "new", "Auto-approval for classified spend batches"),
    ("f25a_proc_10", "25A", "mod_proc", "Leverage Generative AI for Your Initial Training", "new", "GenAI-assisted initial spend classification training"),
    ("f25a_proc_11", "25A", "mod_proc", "Integrate and Extend Procurement Using REST Resources", "enhanced", "Extended REST API coverage for procurement integration"),
    ("f25a_proc_12", "25A", "mod_proc", "Include Contacts in Supplier Inactivation Process", "enhanced", "Contact handling during supplier deactivation"),

    # ── 25B Financials (37 features) ──
    ("f25b_fin_01", "25B", "mod_fin", "Lease Approval History", "new", "Complete audit trail for lease approval workflows"),
    ("f25b_fin_02", "25B", "mod_fin", "Lease Approval Workflow Improvements", "enhanced", "Streamlined lease approval routing and delegation"),
    ("f25b_fin_03", "25B", "mod_fin", "Lease Payment Processing Exception Management", "new", "Exception handling and resolution for lease payments"),
    ("f25b_fin_04", "25B", "mod_fin", "Automated Rent Increases for Revenue Leases", "new", "Automatic rent escalation calculation for revenue leases"),
    ("f25b_fin_05", "25B", "mod_fin", "Asset Transfer to Another Book", "new", "Transfer fixed assets between asset books"),
    ("f25b_fin_06", "25B", "mod_fin", "List of Values for Tax and Accounting Attributes in Payables ADFDI Spreadsheet", "enhanced", "LOV support in AP spreadsheet upload for tax and accounting"),
    ("f25b_fin_07", "25B", "mod_fin", "PO-Matched Invoice Edits for Supplier Portal Invoices", "enhanced", "Allow edits to PO-matched invoices from supplier portal"),
    ("f25b_fin_08", "25B", "mod_fin", "Integrated Supply Chain Finance with J.P. Morgan", "new", "Supply chain financing integration with primary bank"),
    ("f25b_fin_09", "25B", "mod_fin", "Integrated Virtual Card Payments for Supplier Invoices", "new", "Virtual card payment method for supplier invoices"),
    ("f25b_fin_10", "25B", "mod_fin", "Approval History for Resubmitted Expense Reports", "enhanced", "Audit trail for expense report resubmissions"),
    ("f25b_fin_11", "25B", "mod_fin", "Manual Creation and Application of Prepayment Invoices", "new", "Manual prepayment invoice management in AR"),
    ("f25b_fin_12", "25B", "mod_fin", "Email of Open Transactions to Customers", "new", "Automated customer communication for open AR items"),
    ("f25b_fin_13", "25B", "mod_fin", "Embedded Banking Services with secondary bank Bank", "new", "Direct banking integration with secondary bank for treasury operations"),
    ("f25b_fin_14", "25B", "mod_fin", "Embedded Banking Services with J.P. Morgan for Real-Time Bank Balances", "new", "Real-time balance visibility with primary bank integration"),
    ("f25b_fin_15", "25B", "mod_fin", "Embedded Banking Services with J.P. Morgan for Cross-Border Payments", "new", "Cross-border payment processing via primary bank integration"),
    ("f25b_fin_16", "25B", "mod_fin", "Employee Bank Account Ownership Verification Workflow", "new", "Bank account verification workflow for employee payments"),
    ("f25b_fin_17", "25B", "mod_fin", "Categorization and Processing of Billable Asset Transactions", "enhanced", "JV billable asset transaction handling"),
    ("f25b_fin_18", "25B", "mod_fin", "Intra-Governmental Payment and Collection - IPAC Process", "new", "US Federal IPAC payment processing"),
    ("f25b_fin_19", "25B", "mod_fin", "Balance Maintenance Opt-Out for Supporting References", "enhanced", "Performance optimization for GL supporting references"),
    ("f25b_fin_20", "25B", "mod_fin", "Sponsored Project Cost Distribution Using Available Award Funding", "new", "Award-based cost distribution for sponsored projects"),
    ("f25b_fin_21", "25B", "mod_fin", "Configuration Simplification for Payables Withholding Tax Calculation", "enhanced", "Simplified withholding tax setup in payables"),
    ("f25b_fin_22", "25B", "mod_fin", "Turnkey Tax Activation for Avalara with Additional Options", "new", "Extended Avalara tax integration options"),
    ("f25b_fin_23", "25B", "mod_fin", "E-reporting for France", "regulatory", "French e-reporting regulatory compliance"),
    ("f25b_fin_24", "25B", "mod_fin", "JPK Accounting File Format Update for Poland", "regulatory", "Poland JPK audit file format compliance update"),

    # ── 25B Procurement (key features from 52 total) ──
    ("f25b_proc_01", "25B", "mod_proc", "Redwood: Navigate to Tasks Using Purchasing Landing Page", "enhanced", "New Redwood landing page for procurement with KPIs"),
    ("f25b_proc_02", "25B", "mod_proc", "Redwood: Search and Process Requisition Lines Using a Redwood Page", "enhanced", "Redwood-native requisition line processing"),
    ("f25b_proc_03", "25B", "mod_proc", "Redwood: Create Purchase Order Changes as a Buyer", "enhanced", "Redwood PO change order creation"),
    ("f25b_proc_04", "25B", "mod_proc", "Summarize Negotiation Approval Attachments with Generative AI", "new", "GenAI-powered summary of negotiation documents for approvers"),
    ("f25b_proc_05", "25B", "mod_proc", "Summarize Award Approval Attachments with Generative AI", "new", "GenAI-powered summary of award documents for approvers"),
    ("f25b_proc_06", "25B", "mod_proc", "Classify Transactions Using Artificial Intelligence", "new", "AI-based spend transaction classification"),
    ("f25b_proc_07", "25B", "mod_proc", "Generate Rules Using Artificial Intelligence", "new", "AI-generated spend classification rules"),
    ("f25b_proc_08", "25B", "mod_proc", "Extract Key Terms from Contract Documents Using Generative AI", "new", "GenAI extraction of key contract terms"),
    ("f25b_proc_09", "25B", "mod_proc", "Classify Key Terms in Contracts", "new", "Contract key term classification and tagging"),
    ("f25b_proc_10", "25B", "mod_proc", "Manage and Track Supplier Kanban Cards Through Supplier Portal", "new", "Supplier-facing kanban replenishment tracking"),

    # ── 25C Financials (key features) ──
    ("f25c_fin_01", "25C", "mod_fin", "AI Agent: B2B Message Processor", "new", "AI agent for automated B2B message processing and routing"),
    ("f25c_fin_02", "25C", "mod_fin", "Redwood: Simplify Configuration and Processing for B2B Messaging", "enhanced", "Streamlined B2B messaging setup and operations"),
    ("f25c_fin_03", "25C", "mod_fin", "Lease Reporting for Prior Periods", "new", "Historical period reporting for lease portfolio"),
    ("f25c_fin_04", "25C", "mod_fin", "Mass Activation and Cancellation of Lease Contracts and Amendments", "new", "Bulk lease lifecycle management"),
    ("f25c_fin_05", "25C", "mod_fin", "Asset Transfer to Another Book Across Ledgers", "new", "Cross-ledger asset transfer capability"),
    ("f25c_fin_06", "25C", "mod_fin", "Expense Policy Inquiry Using Expenses Policy Agent for Touchless Expenses", "new", "AI agent for expense policy Q&A with primary bank card integration"),
    ("f25c_fin_07", "25C", "mod_fin", "Predictive Cash Forecasting", "new", "AI-powered cash flow prediction using AP/AR patterns"),
    ("f25c_fin_08", "25C", "mod_fin", "Integrated Banking and Payments with Bank of America", "new", "Direct banking integration with Bank of America"),
    ("f25c_fin_09", "25C", "mod_fin", "Automatic Posting Upon Approval of Manual Subledger Entry", "enhanced", "Automated GL posting after subledger approval"),
    ("f25c_fin_10", "25C", "mod_fin", "Optimized Create Accounting Orchestration for Multi-Ledger Processing", "enhanced", "Performance improvement for multi-ledger accounting automation"),
    ("f25c_fin_11", "25C", "mod_fin", "Enhanced Auto Post Submission Options for Journal Approvals", "enhanced", "Flexible auto-posting configuration for approved journals"),
    ("f25c_fin_12", "25C", "mod_fin", "Automated Intercompany Cross Charge of Payables Invoices", "new", "Automated IC cross-charge from AP invoices"),
    ("f25c_fin_13", "25C", "mod_fin", "Fiscal Document Generation Update for Brazilian VAT Reform", "regulatory", "Brazil VAT reform compliance for fiscal documents"),
    ("f25c_fin_14", "25C", "mod_fin", "Redwood: Comply with French E-Reporting Requirements", "regulatory", "French e-reporting Redwood UI compliance"),
    ("f25c_fin_15", "25C", "mod_fin", "Redwood: Validate Supplier Bank Accounts", "enhanced", "Redwood-native supplier bank validation"),

    # ── 25A Project Management (12 features) ──
    ("f25a_ppm_01", "25A", "mod_ppm", "Advanced Project Contract Prepayment Billing", "new", "Enhanced prepayment billing for project contracts"),
    ("f25a_ppm_02", "25A", "mod_ppm", "Revenue Adjustments Driven From Invoice Changes for As Billed Revenue Plan", "enhanced", "Auto revenue adjustment on invoice changes"),
    ("f25a_ppm_03", "25A", "mod_ppm", "Payroll Cost Distribution to Projects Using Payroll Costing Configuration", "new", "Project-level payroll cost allocation via costing config"),
    ("f25a_ppm_04", "25A", "mod_ppm", "Planning and Reporting Using a Subset of Resource Classes", "enhanced", "Flexible resource class filtering in project planning"),
    ("f25a_ppm_05", "25A", "mod_ppm", "Revenue Planning in the Financial Project Plan", "new", "Revenue planning integrated into financial project plans"),
    ("f25a_ppm_06", "25A", "mod_ppm", "Project Program Analysis and Action Plan Generation", "new", "Program-level analysis with auto-generated action plans"),

    # ── 25A Risk Management (12 features) ──
    ("f25a_risk_01", "25A", "mod_fin", "GenAI Role Briefing Report for Access Certification", "new", "AI-generated role summaries for access certification reviews"),
    ("f25a_risk_02", "25A", "mod_fin", "Transaction Controls Supports EPM-ARCS and EPM-FCCS Data Sources", "enhanced", "Extended data source support for financial controls"),
    ("f25a_risk_03", "25A", "mod_fin", "Access Controls Supports EPM-FCCS and OCI Data Sources", "enhanced", "Cloud-native data source support for access controls"),
    ("f25a_risk_04", "25A", "mod_fin", "Risk and Security Snapshot Report", "new", "Point-in-time risk posture reporting"),

    # 25D and 26A features are scraped live from Oracle docs via engines/oracle_scraper.py
    # No hardcoded features for these releases — the scraper is the single source of truth
]

RELEASES = [
    ("25A", "Oracle Cloud 25A", "2025-01-21", "past"),
    ("25B", "Oracle Cloud 25B", "2025-04-15", "past"),
    ("25C", "Oracle Cloud 25C", "2025-07-15", "past"),
    ("25D", "Oracle Cloud 25D", "2025-10-14", "past"),
    ("26A", "Oracle Cloud 26A", "2026-01-20", "current"),
]

# ══════════════════════════════════════════════════════════════
# CUSTOM CONFIGURATIONS (client-specific template — populated per engagement)
# ══════════════════════════════════════════════════════════════

CUSTOM_CONFIGS = [
    ("cfg_01", "Revenue cycle system Claims Integration", "mod_fin", "integration", "high", 5, "AP/AR data exchange with R1 via REST APIs"),
    ("cfg_02", "Custom Intercompany Elimination Rules", "mod_fin", "extension", "high", 3, "multi-hospital IC elimination logic for multi-state consolidation"),
    ("cfg_03", "ASC Billing Feed", "mod_fin", "integration", "high", 4, "Ambulatory surgery billing integration post-acquisition"),
    ("cfg_04", "Market-Level Cost Center Hierarchy", "mod_fin", "personalization", "medium", 2, "Custom cost center roll-up for regional markets"),
    ("cfg_05", "CMS Cost Report Extract", "mod_fin", "report", "high", 3, "Regulatory cost report data extraction for CMS filing"),
    ("cfg_06", "Custom AP Three-Way Match Workflow", "mod_fin", "workflow", "medium", 4, "Modified AP approval for PO-matched invoices with tolerance"),
    ("cfg_07", "EHR Charge Master Integration", "mod_fin", "integration", "high", 6, "Clinical charge capture feed from EHR to Oracle AR"),
    ("cfg_08", "Custom GL Close Calendar", "mod_fin", "personalization", "low", 1, "Modified GL close schedule for health system fiscal year"),
    ("cfg_09", "Clinical Engineering PO Feed", "mod_proc", "integration", "medium", 3, "Automated PO creation for clinical equipment services"),
    ("cfg_10", "GPO Contract Price Integration", "mod_proc", "integration", "high", 4, "Group purchasing organization contract pricing feed"),
    ("cfg_11", "Custom Requisition Approval Hierarchy", "mod_proc", "workflow", "medium", 2, "Modified approval chain for clinical supply requisitions"),
    ("cfg_12", "Pharmaceutical Formulary Compliance Check", "mod_proc", "extension", "medium", 3, "Custom validation against hospital formulary for pharmacy POs"),
    ("cfg_13", "HRIS HCM Inbound Feed", "mod_hcm", "integration", "high", 5, "Employee data sync from HRIS to Oracle HCM"),
    ("cfg_14", "Agency Staffing Contractor Tracking", "mod_hcm", "extension", "medium", 2, "Custom tracking for 5,892 contingent workers across IT"),
    ("cfg_15", "Custom Payroll Tax Configuration", "mod_hcm", "personalization", "medium", 2, "Multi-state tax configuration for multi-state operations"),
    ("cfg_16", "Time &amp; Attendance system Time Integration", "mod_hcm", "integration", "high", 4, "Clinical staffing time data feed to Oracle Payroll"),
    ("cfg_17", "Capital Project Approval Workflow", "mod_ppm", "workflow", "medium", 2, "Custom capital expenditure approval chain"),
    ("cfg_18", "Special-Status Asset Depreciation Rules", "mod_fin", "extension", "low", 1, "Special depreciation handling for special-status property"),
    ("cfg_19", "Custom Budget Upload Template", "mod_epm", "personalization", "low", 1, "Modified budget upload format for regional-market-level planning"),
    ("cfg_20", "Custom Financial Consolidation Rules", "mod_epm", "extension", "high", 3, "Multi-entity consolidation for 90+ hospital reporting"),
    ("cfg_21", "Salesforce Care Management Integration", "mod_fin", "integration", "medium", 3, "Care management referral cost tracking from Salesforce"),
    ("cfg_22", "Custom PO Receipt Tolerance Rules", "mod_proc", "personalization", "low", 1, "Health-system specific receipt tolerance thresholds"),
    ("cfg_23", "Oracle-to-GCP BigQuery Data Extract", "mod_fin", "integration", "high", 5, "Enterprise data platform feed from Oracle ERP to GCP"),
    ("cfg_24", "Custom Expense Policy Engine", "mod_fin", "extension", "medium", 2, "Health system travel and expense policies"),
    ("cfg_25", "VBC Shared Savings Accrual", "mod_fin", "extension", "medium", 2, "Value-based care shared savings revenue accrual logic"),
]

# ══════════════════════════════════════════════════════════════
# IMPLEMENTATION BLUEPRINT — client Oracle Cloud fingerprint (sample)
# Which functional areas are enabled, at what level, and what's NOT implemented
# ══════════════════════════════════════════════════════════════

# (area_id, area_name, module_id, is_enabled, impl_level, go_live_date, monthly_vol, key_setups_json, notes)
FUNCTIONAL_AREAS = [
    # ── Financials: Core ──
    ("fa_gl", "General Ledger", "mod_fin", 1, "advanced", "2023-01-15", 4500,
     '{"chart_of_accounts": "multi-segment (entity-cost center-account-sub-account)", "calendar": "custom health system fiscal year", "multi-currency": true, "secondary_ledger": "GAAP + statutory", "avg_close_days": 8}',
     "Core GL with multi-entity consolidation across the hospital portfolio. Custom close calendar aligned to health system fiscal year."),
    ("fa_ap", "Accounts Payable", "mod_fin", 1, "advanced", "2023-01-15", 36000,
     '{"matching_rule": "3-way with tolerance", "payment_methods": ["check", "ACH", "wire", "virtual_card"], "invoice_sources": ["PO-matched", "non-PO", "recurring", "revenue-cycle feed"], "approval_levels": 4}',
     "Heavy volume AP with custom 3-way match workflow and revenue cycle system integration."),
    ("fa_ar", "Accounts Receivable", "mod_fin", 1, "advanced", "2023-01-15", 28000,
     '{"revenue_sources": ["patient_billing_via_rev_cycle", "third_party_payer", "inter-entity"], "lockbox": true, "auto_receipt": true, "dunning": true}',
     "Patient billing routed through R1; Oracle AR handles payer and inter-entity receivables."),
    ("fa_fa", "Fixed Assets", "mod_fin", 1, "standard", "2023-01-15", 2200,
     '{"asset_books": ["corporate", "tax", "special-status"], "depreciation_methods": ["straight-line", "MACRS"], "mass_additions_from": "PO receipts"}',
     "Three asset books including special special-status property depreciation rules."),
    ("fa_cm", "Cash Management", "mod_fin", 1, "standard", "2023-01-15", 8500,
     '{"bank_accounts": 45, "auto_reconciliation": true, "cash_positioning": "daily", "embedded_banking": false}',
     "45 bank accounts across entities. Embedded banking not yet enabled (evaluating primary/secondary banks integration)."),
    ("fa_exp", "Expense Management", "mod_fin", 1, "standard", "2023-01-15", 12000,
     '{"corporate_card": "primary bank", "receipt_capture": "mobile OCR", "policy_engine": "custom", "touchless_rate": 0.35}',
     "Custom expense policy engine for health system travel. 35% touchless processing rate."),
    ("fa_tax", "Tax Compliance", "mod_fin", 1, "advanced", "2023-01-15", 3500,
     '{"jurisdictions": 16, "tax_engine": "native Oracle", "1099_filing": true, "sales_tax_exempt": "partial (varies by state)"}',
     "Multi-state tax across multiple states. Mix of exempt and taxable depending on entity type and state."),
    ("fa_ic", "Intercompany Accounting", "mod_fin", 1, "advanced", "2023-01-15", 6000,
     '{"entity_count": 90, "elimination_rules": "custom", "netting": true, "auto_matching": false}',
     "multi-entity intercompany with custom elimination rules. Auto-matching not yet implemented."),
    ("fa_slah", "Subledger Accounting Hub", "mod_fin", 1, "standard", "2023-06-01", 0,
     '{"sources": ["revenue cycle system", "EHR charge master"], "accounting_rules": "custom for healthcare revenue"}',
     "Accounting Hub processes non-Oracle subledger data from revenue cycle and EHR."),

    # ── Financials: NOT Implemented ──
    ("fa_lease", "Leases", "mod_fin", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. the client uses a third-party lease management system (third-party lease system). All lease features in Oracle releases are irrelevant."),
    ("fa_jv", "Joint Ventures", "mod_fin", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. the client does not have joint venture structures. All JV features are irrelevant."),
    ("fa_rev_rec", "Revenue Recognition (ASC 606)", "mod_fin", 0, "none", None, 0, None,
     "NOT IMPLEMENTED in Oracle. Revenue recognition handled by revenue cycle system system and EHR charge capture. Oracle AR receives the downstream output."),
    ("fa_b2b", "B2B Collaboration Messaging", "mod_fin", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. the client does not use Oracle's B2B messaging. EDI handled by third-party (third-party EDI provider)."),
    ("fa_scf", "Supply Chain Finance", "mod_fin", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. Evaluating primary bank integration from 25B but not yet enabled."),
    ("fa_embed_bank", "Embedded Banking Services", "mod_fin", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. Under evaluation. primary bank and secondary bank integrations from 25B are candidate features for adoption."),

    # ── Procurement: Core ──
    ("fa_po", "Purchase Orders", "mod_proc", 1, "advanced", "2023-01-15", 18000,
     '{"auto_sourcing": true, "blanket_agreements": true, "receipt_routing": "3-way match", "clinical_supply_POs": 0.65}',
     "65% of PO volume is clinical supplies. Custom receipt tolerance rules for health system."),
    ("fa_req", "Requisitions", "mod_proc", 1, "advanced", "2023-01-15", 22000,
     '{"approval_hierarchy": "custom clinical + admin", "catalog_ordering": true, "punch-out": ["Distributor A", "Distributor B", "Distributor C"]}',
     "Custom approval hierarchy separating clinical and administrative spend."),
    ("fa_sourcing", "Sourcing & Negotiations", "mod_proc", 1, "standard", "2023-06-01", 800,
     '{"event_types": ["RFQ", "RFP", "auction"], "gpo_integration": true}',
     "Integrated with GPO contract pricing (GPO). Moderate usage."),
    ("fa_supplier", "Supplier Management", "mod_proc", 1, "standard", "2023-01-15", 1500,
     '{"active_suppliers": 12000, "qualification": "basic", "diversity_tracking": true}',
     "12K active suppliers. Basic qualification — Supplier Qualification module not fully deployed."),
    ("fa_contracts", "Procurement Contracts", "mod_proc", 1, "standard", "2023-06-01", 400,
     '{"contract_types": ["blanket", "standard"], "renewal_tracking": "manual"}',
     "Contract management active but no AI term extraction or compliance monitoring."),

    # ── Procurement: NOT Implemented ──
    ("fa_spend_class", "Spend Classification", "mod_proc", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. Spend categorization done manually by procurement team. AI classification features from 25B are candidate for adoption."),
    ("fa_supplier_qual", "Supplier Qualification (Advanced)", "mod_proc", 0, "none", None, 0, None,
     "NOT IMPLEMENTED beyond basic. Advanced qualification with action plans from 25A Redwood not enabled."),
    ("fa_kanban", "Supplier Kanban / VMI", "mod_proc", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. Vendor-managed inventory handled outside Oracle via primary distributors portals."),

    # ── HCM (limited — HRIS is primary) ──
    ("fa_payroll", "Payroll", "mod_hcm", 1, "advanced", "2023-01-15", 42000,
     '{"pay_frequency": "bi-weekly", "employee_count": 100000, "states_count": "multi-state", "time_source": "Time &amp; Attendance system", "garnishments": true}',
     "Payroll for ~100K employees across multiple states. Time data from Time &amp; Attendance system integration. HRIS is HCM core."),
    ("fa_benefits", "Benefits Administration", "mod_hcm", 1, "standard", "2023-01-15", 8000,
     '{"plan_types": ["medical", "dental", "vision", "life", "401k", "HSA"], "open_enrollment": "annual", "life_events": true}',
     "Benefits admin in Oracle HCM. Employee self-service via HRIS portal."),

    # ── HCM: NOT in Oracle ──
    ("fa_core_hr", "Core HR / Talent / Recruiting", "mod_hcm", 0, "none", None, 0, None,
     "NOT IN ORACLE. Core HR, talent management, recruiting, onboarding, learning all in HRIS. Oracle HCM scope is payroll + benefits only."),
    ("fa_absence", "Absence Management", "mod_hcm", 0, "none", None, 0, None,
     "NOT IN ORACLE. Absence tracking handled in Time &amp; Attendance system for clinical staff, HRIS for corporate."),

    # ── PPM ──
    ("fa_projects", "Project Management (Capital)", "mod_ppm", 1, "standard", "2023-06-01", 350,
     '{"project_types": ["capital construction", "IT infrastructure", "clinical equipment"], "billing": false, "grants": false}',
     "Capital project tracking only. No project billing or grants. Construction and clinical equipment projects."),

    # ── PPM: NOT Implemented ──
    ("fa_grants", "Grants Management", "mod_ppm", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. Research grants managed in separate system (limited research activity)."),
    ("fa_project_billing", "Project Billing", "mod_ppm", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. the client does not bill externally for project work."),

    # ── EPM ──
    ("fa_budgeting", "Planning & Budgeting", "mod_epm", 1, "standard", "2023-06-01", 1200,
     '{"budget_structure": "regional market > hospital > department", "forecast_cycles": "annual + quarterly reforecast", "driver_based": false}',
     "Regional-market-level budgeting with custom upload template. Not using driver-based planning yet."),
    ("fa_consolidation", "Financial Consolidation (FCCS)", "mod_epm", 1, "advanced", "2023-06-01", 0,
     '{"entities": 90, "minority_interest": true, "currency_translation": true, "custom_elimination": true}',
     "multi-entity consolidation with minority interest handling. Custom elimination rules for special-status entities."),
    ("fa_recon", "Account Reconciliation (ARCS)", "mod_epm", 1, "standard", "2023-06-01", 0,
     '{"reconciliation_count": 2400, "auto_certified": 0.40, "risk_rated": true}',
     "2,400 monthly reconciliations. 40% auto-certified. Risk-rated prioritization."),

    # ── EPM: NOT Implemented ──
    ("fa_narrative", "Narrative Reporting", "mod_epm", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. Board reports and management narratives produced manually in Word/PowerPoint."),
    ("fa_profitability", "Profitability & Cost Management", "mod_epm", 0, "none", None, 0, None,
     "NOT IMPLEMENTED. Service line profitability done in separate analytics platform."),

    # ── SCM: NOT Implemented (procurement only) ──
    ("fa_inventory", "Inventory Management", "mod_scm", 0, "none", None, 0, None,
     "NOT IN ORACLE. Clinical inventory managed by primary distributors supply chain systems. Oracle handles procurement only."),
    ("fa_order_mgmt", "Order Management", "mod_scm", 0, "none", None, 0, None,
     "NOT APPLICABLE. the client does not sell physical goods."),
    ("fa_manufacturing", "Manufacturing", "mod_scm", 0, "none", None, 0, None,
     "NOT APPLICABLE. the client is a healthcare provider, not a manufacturer."),
]

# Feature-to-functional-area keyword mapping for relevance scoring
# Maps keywords in release feature titles to the functional areas they affect
FEATURE_AREA_KEYWORDS = {
    "fa_lease": ["Lease", "Right-of-Use", "ROU", "Sublease", "Amortization Schedule"],
    "fa_jv": ["Joint Venture", "JV "],
    "fa_b2b": ["B2B", "Collaboration Messaging", "Trading Partner"],
    "fa_scf": ["Supply Chain Finance"],
    "fa_embed_bank": ["Embedded Banking"],
    "fa_rev_rec": ["Revenue Recognition", "ASC 606"],
    "fa_gl": ["General Ledger", "GL ", "Journal", "Subledger", "Close", "Accounting Hub", "Ledger"],
    "fa_ap": ["Payable", "Invoice", "Payment", "Supplier Payment", "Withholding Tax", "Three-Way Match", "Lockbox"],
    "fa_ar": ["Receivable", "Receipt", "Cash Application", "Dunning", "Collection"],
    "fa_fa": ["Asset", "Depreciation", "Asset Transfer"],
    "fa_cm": ["Cash Management", "Bank Statement", "Bank Balance", "Cash Forecast", "Reconciliation", "Cash Position"],
    "fa_exp": ["Expense", "Receipt Capture", "Travel"],
    "fa_tax": ["Tax", "1099", "GST", "VAT", "SAF-T", "E-reporting", "Fiscal Document"],
    "fa_ic": ["Intercompany", "Cross Charge", "IC ", "Netting"],
    "fa_po": ["Purchase Order", "PO "],
    "fa_req": ["Requisition"],
    "fa_sourcing": ["Sourcing", "Negotiation", "Award", "RFQ", "Auction"],
    "fa_supplier": ["Supplier", "Vendor"],
    "fa_supplier_qual": ["Supplier Qualification", "Supplier Action Plan"],
    "fa_spend_class": ["Spend Classification", "Classify Transaction"],
    "fa_kanban": ["Kanban", "VMI"],
    "fa_contracts": ["Contract"],
    "fa_payroll": ["Payroll", "Pay Cycle"],
    "fa_benefits": ["Benefit", "Enrollment"],
    "fa_core_hr": ["Talent", "Recruiting", "Onboarding", "Learning", "Workforce"],
    "fa_absence": ["Absence", "Leave"],
    "fa_projects": ["Project"],
    "fa_grants": ["Grant", "Sponsored", "Award Funding"],
    "fa_budgeting": ["Budget", "Planning", "Forecast"],
    "fa_consolidation": ["Consolidation", "FCCS", "Elimination"],
    "fa_recon": ["Reconciliation", "ARCS", "Account Recon"],
    "fa_narrative": ["Narrative Reporting"],
    "fa_profitability": ["Profitability", "Cost Management"],
    "fa_inventory": ["Inventory"],
    "fa_order_mgmt": ["Order Management", "Sales Order"],
    "fa_manufacturing": ["Manufacturing", "Production"],
}

# ══════════════════════════════════════════════════════════════
# ENHANCEMENTS (backlog)
# ══════════════════════════════════════════════════════════════

ENHANCEMENTS = [
    # (id, module, process_area, title, description, requester, political_priority, effort_hrs, projected_savings)
    ("enh_01", "mod_fin", "pa_ap", "Intelligent Payment Matching", "AI-assisted matching of payments to invoices for remittance without reference numbers", "role_ap_clerk", 3, 160, 420000),
    ("enh_02", "mod_fin", "pa_gl", "Automated GL Close Checklist", "Automated tracking and sequencing of GL close tasks with dependency management", "role_controller", 9, 120, 280000),
    ("enh_03", "mod_fin", "pa_ap", "Duplicate Invoice Detection Enhancement", "ML model to detect near-duplicate invoices before payment", "role_ap_clerk", 4, 80, 350000),
    ("enh_04", "mod_proc", "pa_po", "PO Auto-Generation from Consumption Patterns", "Predict and auto-generate replenishment POs from historical consumption", "role_proc_buyer", 5, 200, 180000),
    ("enh_05", "mod_fin", "pa_ar", "Automated Cash Application for EFT Payments", "ML-based cash application for electronic payments without remittance detail", "role_ar_analyst", 6, 140, 310000),
    ("enh_06", "mod_fin", "pa_exp", "Mobile Expense Receipt OCR Improvement", "Enhanced OCR for medical conference and travel receipts", "role_expense_admin", 8, 60, 45000),
    ("enh_07", "mod_fin", "pa_ic", "Automated Intercompany Reconciliation", "Auto-reconcile IC balances across the hospital portfolio with exception flagging", "role_controller", 7, 180, 520000),
    ("enh_08", "mod_proc", "pa_supplier", "Supplier Risk Scoring Dashboard", "Real-time supplier financial health and delivery risk scoring", "role_proc_mgr", 4, 240, 150000),
    ("enh_09", "mod_fin", "pa_cm", "Predictive Cash Position Dashboard", "ML-based 30/60/90-day cash forecast from AP/AR aging", "role_treasury", 6, 200, 380000),
    ("enh_10", "mod_fin", "pa_tax", "Multi-State Tax Automation", "Automated tax calculation and filing for multi-state operations", "role_tax_mgr", 5, 160, 220000),
    ("enh_11", "mod_hcm", "pa_payroll", "Predictive Payroll Error Detection", "Flag likely payroll errors before processing using historical patterns", "role_payroll", 3, 120, 290000),
    ("enh_12", "mod_fin", "pa_gl", "Real-Time Flash Close Dashboard", "Preliminary close results within 2 business days of month-end", "role_controller", 10, 240, 180000),
    ("enh_13", "mod_proc", "pa_req", "Smart Requisition Routing", "AI-based routing of requisitions to optimal supplier/contract", "role_proc_buyer", 4, 100, 260000),
    ("enh_14", "mod_fin", "pa_fa", "Asset Lifecycle Prediction", "Predict remaining useful life and replacement timing for clinical assets", "role_fa_analyst", 2, 180, 160000),
    ("enh_15", "mod_epm", "pa_budgeting", "AI-Assisted Budget Variance Explanation", "Auto-generate variance narratives for budget reviews", "role_budget_analyst", 7, 140, 95000),
    ("enh_16", "mod_fin", "pa_ap", "Vendor Payment Term Optimization", "Analyze and recommend optimal payment terms by vendor/category", "role_ap_clerk", 3, 100, 480000),
    ("enh_17", "mod_proc", "pa_sourcing", "Contract Compliance Monitoring", "Automated tracking of contract term compliance and spend leakage", "role_sourcing", 5, 200, 750000),
    ("enh_18", "mod_fin", "pa_ar", "Patient Payment Plan Intelligence", "Optimize patient payment plan terms based on propensity-to-pay model", "role_ar_analyst", 6, 160, 410000),
    ("enh_19", "mod_hcm", "pa_benefits", "Benefits Cost Projection Model", "Forecast benefits cost by plan type with demographic trend analysis", "role_benefits", 4, 180, 190000),
    ("enh_20", "mod_fin", "pa_gl", "Automated Journal Entry Anomaly Detection", "ML-based detection of unusual journal entries for audit support", "role_gl_acct", 5, 140, 230000),
    ("enh_21", "mod_proc", "pa_po", "Clinical Supply Demand Forecasting", "Predict supply demand by department using census and procedure volume", "role_proc_buyer", 6, 220, 340000),
    ("enh_22", "mod_fin", "pa_ic", "IC Transaction Matching Engine", "Automated matching of intercompany transactions across 90 entities", "role_gl_acct", 8, 160, 440000),
    ("enh_23", "mod_fin", "pa_cm", "Bank Fee Analysis and Optimization", "Analyze bank fees across all accounts and recommend consolidation", "role_treasury", 2, 80, 210000),
    ("enh_24", "mod_proc", "pa_supplier", "Supplier Diversity Tracking Dashboard", "Track and report supplier diversity spend for regulatory compliance", "role_supplier_admin", 7, 100, 35000),
    ("enh_25", "mod_fin", "pa_ap", "Invoice Processing SLA Dashboard", "Real-time SLA tracking for AP processing by invoice type and source", "role_ap_clerk", 3, 60, 120000),
    ("enh_26", "mod_fin", "pa_gl", "Consolidation Automation for Monthly Reporting", "Automated multi-entity consolidation with minority interest handling", "role_controller", 9, 200, 320000),
    ("enh_27", "mod_proc", "pa_req", "Approval Bottleneck Detection", "Identify and alert on approval workflow bottlenecks in real-time", "role_proc_mgr", 4, 80, 170000),
    ("enh_28", "mod_fin", "pa_exp", "Travel Policy Compliance Predictor", "Pre-trip prediction of likely policy violations with guidance", "role_expense_admin", 3, 100, 85000),
    ("enh_29", "mod_hcm", "pa_payroll", "Overtime Prediction and Alerting", "Forecast overtime hours by department 2 weeks ahead", "role_payroll", 5, 120, 550000),
    ("enh_30", "mod_fin", "pa_ar", "Revenue Leakage Detection", "Identify unbilled services and charge capture gaps from clinical data", "role_ar_analyst", 8, 200, 1200000),
]


def populate_db():
    """Generate all synthetic data."""
    init_db()
    conn = get_db()

    # ── Oracle Modules ──
    for m in ORACLE_MODULES:
        conn.execute(
            "INSERT OR IGNORE INTO oracle_modules VALUES (?,?,?,?,?,?)", m
        )

    # ── Process Areas ──
    for pa in PROCESS_AREAS:
        conn.execute(
            "INSERT OR IGNORE INTO process_areas VALUES (?,?,?,?,?,?,?,?)", pa
        )

    # ── User Roles ──
    for r in USER_ROLES:
        conn.execute(
            "INSERT OR IGNORE INTO user_roles VALUES (?,?,?,?,?)", r
        )

    # ── Custom Configs ──
    for cfg in CUSTOM_CONFIGS:
        conn.execute(
            "INSERT OR IGNORE INTO custom_configs VALUES (?,?,?,?,?,?,?,?)",
            (cfg[0], cfg[1], cfg[2], cfg[3], cfg[4], cfg[5], "2025-06-15", cfg[6])
        )

    # ── Functional Areas (Implementation Blueprint) ──
    for fa in FUNCTIONAL_AREAS:
        conn.execute(
            "INSERT OR IGNORE INTO functional_areas VALUES (?,?,?,?,?,?,?,?,?)", fa
        )

    # Build lookup: which functional areas are enabled vs disabled
    enabled_areas = {fa[0] for fa in FUNCTIONAL_AREAS if fa[3] == 1}
    disabled_areas = {fa[0] for fa in FUNCTIONAL_AREAS if fa[3] == 0}

    def match_feature_to_areas(title, description):
        """Match a release feature to functional areas using keyword mapping."""
        matched = []
        text = f"{title} {description}".upper()
        for area_id, keywords in FEATURE_AREA_KEYWORDS.items():
            for kw in keywords:
                if kw.upper() in text:
                    matched.append(area_id)
                    break
        return matched

    # ── Releases ──
    for rel in RELEASES:
        conn.execute(
            "INSERT OR IGNORE INTO releases VALUES (?,?,?,0,?,NULL)", rel
        )

    # Verified Oracle Cloud readiness documentation URLs
    DOC_URLS = {
        ("mod_fin", "25A"): "https://docs.oracle.com/en/cloud/saas/readiness/erp/25a/fins25a/index.html",
        ("mod_fin", "25B"): "https://docs.oracle.com/en/cloud/saas/readiness/erp/25b/fins25b/index.html",
        ("mod_fin", "25C"): "https://docs.oracle.com/en/cloud/saas/readiness/erp/25c/fins25c/index.html",
        ("mod_fin", "25D"): "https://docs.oracle.com/en/cloud/saas/readiness/erp/25d/fins25d/index.html",
        ("mod_fin", "26A"): "https://docs.oracle.com/en/cloud/saas/readiness/erp/26a/fins26a/index.html",
        ("mod_proc", "25A"): "https://docs.oracle.com/en/cloud/saas/readiness/scm/25a/proc25a/25A-procurement-wn-f35530.htm",
        ("mod_proc", "25B"): "https://docs.oracle.com/en/cloud/saas/readiness/scm/25b/proc25b/25B-procurement-wn-f36870.htm",
        ("mod_proc", "25C"): "https://docs.oracle.com/en/cloud/saas/readiness/scm/25c/proc25c/25C-procurement-wn-f38421.htm",
        ("mod_proc", "25D"): "https://docs.oracle.com/en/cloud/saas/readiness/scm/25d/proc25d/25D-procurement-wn-f39582.htm",
        ("mod_proc", "26A"): "https://docs.oracle.com/en/cloud/saas/readiness/scm/26a/proc26a/index.html",
        ("mod_ppm", "25A"): "https://docs.oracle.com/en/cloud/saas/readiness/erp/25a/ppm25a/25A-ppm-wn-t61843.htm",
        ("mod_ppm", "25D"): "https://docs.oracle.com/en/cloud/saas/readiness/erp/25d/ppm25d/index.html",
        ("mod_ppm", "26A"): "https://docs.oracle.com/en/cloud/saas/readiness/erp/26a/ppm26a/index.html",
        # Risk Management docs (features stored under mod_fin)
        # 25D Risk: https://docs.oracle.com/en/cloud/saas/readiness/erp/25d/risk25d/index.html
        # 26A Risk: https://docs.oracle.com/en/cloud/saas/readiness/erp/26a/risk26a/index.html
    }

    def get_doc_url(release_id, module_id):
        """Look up the verified Oracle readiness doc URL for a module+release."""
        return DOC_URLS.get((module_id, release_id))

    # ── Real Release Features with AI classification ──
    # Classification now uses implementation blueprint: features for disabled
    # functional areas are marked 'not_applicable' instead of being scored
    for feat in REAL_FEATURES:
        fid, release, module, title, change_type, desc = feat

        # Step 1: Match feature to functional areas
        matched_areas = match_feature_to_areas(title, desc)

        # Step 2: Check if feature targets a functional area the client hasn't implemented
        targets_disabled = any(a in disabled_areas for a in matched_areas)
        targets_enabled = any(a in enabled_areas for a in matched_areas)

        # If feature ONLY maps to disabled areas, it's not applicable to this client
        if matched_areas and targets_disabled and not targets_enabled:
            ai_class = "not_applicable"
            impact = 0.0
            roi = 0
            effort = 0
        else:
            # Standard classification for features relevant to this implementation
            if change_type == "regulatory":
                ai_class = "critical"
                impact = round(random.uniform(7.0, 9.5), 1)
                roi = 0  # compliance, not ROI
                effort = round(random.uniform(8, 40), 0)
            elif "AI" in title or "Generative" in title or "Predictive" in title or "Agent" in title:
                ai_class = "beneficial"
                impact = round(random.uniform(6.5, 9.0), 1)
                roi = round(random.uniform(50000, 500000), -3)
                effort = round(random.uniform(16, 80), 0)
            elif "Redwood" in title:
                ai_class = "beneficial"
                impact = round(random.uniform(4.0, 7.0), 1)
                roi = round(random.uniform(10000, 100000), -3)
                effort = round(random.uniform(8, 40), 0)
            elif change_type == "new":
                ai_class = random.choice(["beneficial", "beneficial", "neutral"])
                impact = round(random.uniform(3.0, 8.0), 1)
                roi = round(random.uniform(20000, 300000), -3)
                effort = round(random.uniform(16, 60), 0)
            else:
                ai_class = random.choice(["neutral", "neutral", "beneficial"])
                impact = round(random.uniform(2.0, 6.0), 1)
                roi = round(random.uniform(5000, 80000), -3)
                effort = round(random.uniform(4, 24), 0)

        # Check for config conflicts (only for applicable features)
        affected = []
        if ai_class != "not_applicable":
            for cfg in CUSTOM_CONFIGS:
                if cfg[2] == module and random.random() < 0.12:
                    affected.append(cfg[0])
                    if cfg[4] == "high":
                        ai_class = "risk"
                        impact = round(random.uniform(7.0, 9.0), 1)

        adoption = "adopted" if release in ("25A", "25B") else ("pending" if release == "25C" else "not_evaluated")
        if ai_class == "not_applicable":
            adoption = "not_applicable"

        doc_url = get_doc_url(release, module)

        conn.execute(
            "INSERT OR IGNORE INTO release_features VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (fid, release, module, title, desc, change_type, doc_url, None, ai_class,
             impact, roi, effort, adoption, json.dumps(affected) if affected else None)
        )

    # Update release feature counts
    for rel_id, _, _, _ in RELEASES:
        count = conn.execute("SELECT COUNT(*) FROM release_features WHERE release_id=?", (rel_id,)).fetchone()[0]
        conn.execute("UPDATE releases SET feature_count=? WHERE release_id=?", (count, rel_id))

    # ── Process Transactions (12 months) ──
    base_date = datetime(2025, 7, 1)
    statuses = ["completed", "completed", "completed", "completed", "completed",
                "completed", "completed", "exception", "exception", "abandoned"]
    exception_types = ["validation_error", "missing_data", "approval_timeout",
                       "system_error", "policy_violation", "duplicate_detected", None]
    roles_list = [r[0] for r in USER_ROLES]

    batch_values = []
    for month_offset in range(12):
        month_date = base_date + timedelta(days=month_offset * 30)
        for pa in PROCESS_AREAS:
            pa_id = pa[0]
            base_vol = pa[4]
            # Month-end spike for GL and IC
            month_multiplier = 1.0
            if pa_id in ("pa_gl", "pa_ic", "pa_fa") and month_date.day > 25:
                month_multiplier = 2.5
            # Quarter-end spike
            if month_date.month in (3, 6, 9, 12):
                month_multiplier *= 1.3

            # Generate sample transactions (subset for performance)
            sample_size = min(int(base_vol * month_multiplier * 0.01), 200)
            for _ in range(sample_size):
                tid = str(uuid.uuid4())[:12]
                ts = month_date + timedelta(
                    days=random.randint(0, 29),
                    hours=random.randint(6, 20),
                    minutes=random.randint(0, 59)
                )
                avg_dur = pa[5] * 3600  # convert hours to seconds
                duration = max(30, random.gauss(avg_dur * 0.1, avg_dur * 0.03))
                status = random.choice(statuses)
                role = random.choice(roles_list)
                is_workaround = 1 if random.random() < 0.08 else 0
                exc_type = random.choice(exception_types) if status != "completed" else None

                batch_values.append((
                    tid, pa_id, ts.isoformat(), round(duration, 1),
                    status, role, is_workaround, exc_type
                ))

    conn.executemany(
        "INSERT OR IGNORE INTO process_transactions VALUES (?,?,?,?,?,?,?,?)",
        batch_values
    )

    # ── Process KPIs (12 months per process area) ──
    for month_offset in range(12):
        period = (base_date + timedelta(days=month_offset * 30)).strftime("%Y-%m")
        for pa in PROCESS_AREAS:
            # Trend: slight improvement over time (ERP maturation)
            improvement = 1.0 - (month_offset * 0.008)
            cycle = round(pa[5] * improvement * random.uniform(0.85, 1.15), 1)
            exc_rate = round(random.uniform(0.03, 0.15) * improvement, 3)
            auto_rate = round(pa[7] + (month_offset * 0.005) + random.uniform(-0.02, 0.02), 3)
            auto_rate = min(auto_rate, 0.95)
            throughput = int(pa[4] * random.uniform(0.9, 1.1))
            cost_per = round(random.uniform(2.5, 45.0), 2)
            sla = round(random.uniform(0.82, 0.98), 3)

            conn.execute(
                "INSERT INTO process_kpis (process_area_id, period, avg_cycle_time_hours, "
                "exception_rate, automation_rate, throughput, cost_per_transaction, sla_compliance_pct) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (pa[0], period, cycle, exc_rate, auto_rate, throughput, cost_per, sla)
            )

    # ── Process Improvements ──
    improvements = [
        ("imp_01", "pa_ap", "Auto-match invoices with PO using 3-way tolerance rules", "automation", 380000, 320000, "implemented", "release", "2025-08-01", "2025-10-15"),
        ("imp_02", "pa_gl", "Eliminate manual journal entry for standard accruals", "elimination", 220000, 195000, "implemented", "mining", "2025-09-01", "2025-11-20"),
        ("imp_03", "pa_po", "Standardize requisition approval thresholds across all departments", "standardization", 150000, None, "in_progress", "mining", "2026-01-15", None),
        ("imp_04", "pa_exp", "OCR receipt capture replacing manual entry", "automation", 95000, None, "in_progress", "enhancement", "2026-02-01", None),
        ("imp_05", "pa_ic", "Automated IC transaction matching with exception-only review", "automation", 440000, None, "identified", "mining", "2026-03-15", None),
        ("imp_06", "pa_ar", "Auto-apply cash receipts using ML matching", "automation", 310000, None, "identified", "enhancement", "2026-03-20", None),
        ("imp_07", "pa_cm", "Eliminate redundant bank reconciliation steps", "elimination", 120000, 110000, "implemented", "mining", "2025-07-15", "2025-09-01"),
        ("imp_08", "pa_payroll", "Auto-validate payroll totals against budget before processing", "automation", 180000, None, "identified", "manual", "2026-04-01", None),
    ]

    for imp in improvements:
        conn.execute(
            "INSERT OR IGNORE INTO process_improvements VALUES (?,?,?,?,?,?,?,?,?,?)", imp
        )

    # ── Enhancements ──
    for enh in ENHANCEMENTS:
        roi_score = round(enh[8] / max(enh[7], 1), 1)  # savings per hour of effort
        conn.execute(
            "INSERT OR IGNORE INTO enhancements VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (enh[0], enh[1], enh[2], enh[3], enh[4], enh[5], enh[6],
             roi_score, enh[7], enh[8],
             random.choice(["backlog", "backlog", "backlog", "approved", "in_progress", "completed"]),
             (base_date + timedelta(days=random.randint(-90, 90))).strftime("%Y-%m-%d"))
        )

    # Outcomes for completed enhancements
    completed = conn.execute("SELECT enhancement_id, effort_hours, projected_annual_savings FROM enhancements WHERE status='completed'").fetchall()
    for enh in completed:
        actual_effort = round(enh['effort_hours'] * random.uniform(0.8, 1.5), 0)
        actual_savings = round(enh['projected_annual_savings'] * random.uniform(0.6, 1.3), -3)
        conn.execute(
            "INSERT INTO enhancement_outcomes (enhancement_id, actual_effort, actual_savings_annual, adoption_rate, user_satisfaction, completed_date) "
            "VALUES (?,?,?,?,?,?)",
            (enh['enhancement_id'], actual_effort, actual_savings,
             round(random.uniform(0.65, 0.95), 2), round(random.uniform(3.2, 4.8), 1),
             (base_date + timedelta(days=random.randint(30, 180))).strftime("%Y-%m-%d"))
        )

    # ── Predictions (6 months of cash flow and budget variance) ──
    model_types = ["cashflow", "budget_variance", "procurement_spend", "ap_cycle_time"]
    for mt in model_types:
        conn.execute(
            "INSERT OR IGNORE INTO model_registry VALUES (?,?,?,?,?,?,?)",
            (f"model_{mt}", mt, "1.2", "2025-09-01", round(random.uniform(0.78, 0.94), 3), "stable", f"Production {mt} model")
        )

    for month_offset in range(6):
        pred_date = (base_date + timedelta(days=month_offset * 30)).strftime("%Y-%m-%d")
        target = (base_date + timedelta(days=(month_offset + 1) * 30)).strftime("%Y-%m")
        for mt in model_types:
            predicted = round(random.uniform(1000000, 50000000), -3)
            noise = random.uniform(0.85, 1.15)
            actual = round(predicted * noise, -3) if month_offset < 4 else None
            accuracy = round(1 - abs(1 - noise), 3) if actual else None

            conn.execute(
                "INSERT OR IGNORE INTO predictions VALUES (?,?,?,?,?,?,?,?)",
                (f"pred_{mt}_{month_offset}", mt, pred_date, target,
                 predicted, actual, accuracy, None)
            )

    # ── Morning Briefs (last 14 days) ──
    brief_headlines = [
        "3 process areas showing exception rate increase; AP Matching feature in 25C ready for adoption",
        "GL close cycle time improved 12% month-over-month; 2 new enhancement candidates identified from process mining",
        "25C adoption tracking: 6 features adopted, 3 pending review; AI B2B Message Processor showing early traction",
        "Cash flow forecast accuracy declining; model retraining recommended. Enhancement #07 (IC Recon) delivering 92% of projected savings",
        "Procurement spend anomaly detected in clinical supplies; PO auto-generation enhancement showing strong ROI signal",
        "Expense processing SLA compliance dropped to 84%; root cause: mobile receipt OCR failure rate increased",
        "Budget variance prediction accuracy at 91% for Q3; 25C Predictive Cash Forecasting feature recommended for immediate adoption",
        "Supplier bank validation feature (25C) reduces manual verification by 65% in first week of adoption",
        "Payroll processing exception rate stable at 2.1%; overtime prediction model accuracy improving to 88%",
        "AP cycle time improvement stalled at 32 hours; process mining identifies approval bottleneck in clinical supply invoices",
        "Cross-ledger asset transfer feature (25C) enables consolidated reporting; 3 test scenarios validated in sandbox",
        "Intercompany matching improvement delivered $440K annual savings vs $520K projected; prior recalibrated to 0.85x",
        "3 custom configurations flagged for 25C compatibility review; R1 integration and GCP extract are highest priority",
        "Real-time bank balance feature (25B) adoption at 100%; treasury reports 22% reduction in daily cash position assembly time",
    ]

    for i in range(14):
        brief_date = (datetime(2026, 4, 7) - timedelta(days=13 - i)).strftime("%Y-%m-%d")
        headline = brief_headlines[i % len(brief_headlines)]
        signals = random.randint(2, 8)

        actions = []
        for _ in range(random.randint(2, 5)):
            actions.append({
                "priority": random.choice(["high", "medium", "low"]),
                "action": random.choice([
                    "Review AP exception rate trend",
                    "Evaluate 25C feature for adoption",
                    "Investigate process bottleneck",
                    "Recalibrate prediction model",
                    "Assess custom config compatibility",
                    "Review enhancement outcome data",
                    "Schedule process improvement implementation",
                    "Update benchmark priors from latest outcomes",
                ]),
                "area": random.choice(["pa_ap", "pa_gl", "pa_po", "pa_cm", "pa_ar", "pa_exp"]),
            })

        conn.execute(
            "INSERT OR IGNORE INTO morning_briefs VALUES (?,?,?,?,?,?,?)",
            (f"brief_{i+1:03d}", brief_date, headline,
             json.dumps({"date": brief_date, "signals": signals}),
             json.dumps(actions), signals, round(random.uniform(1.2, 4.5), 1))
        )

    # ── Benchmark Priors ──
    priors = [
        ("release_adoption_rate", "mod_fin", 0.72, 0.12, 8),
        ("release_adoption_rate", "mod_proc", 0.68, 0.14, 6),
        ("release_adoption_rate", "mod_hcm", 0.65, 0.15, 5),
        ("enhancement_roi_accuracy", "mod_fin", 0.85, 0.10, 12),
        ("enhancement_roi_accuracy", "mod_proc", 0.82, 0.11, 8),
        ("process_improvement_ramp", "mod_fin", 12.0, 3.0, 6),
        ("process_improvement_ramp", "mod_proc", 14.0, 4.0, 4),
        ("prediction_accuracy", "mod_fin", 0.89, 0.05, 24),
        ("prediction_accuracy", "mod_proc", 0.84, 0.07, 12),
    ]

    for pt, mod, mean, std, n in priors:
        conn.execute(
            "INSERT INTO benchmark_priors (prior_type, module_id, prior_mean, prior_std, sample_size, last_updated, version) "
            "VALUES (?,?,?,?,?,?,?)",
            (pt, mod, mean, std, n, "2026-04-01", random.randint(1, 5))
        )

    # ── Release Adoption records for past releases (25A, 25B have hardcoded features) ──
    adopted_features = conn.execute(
        "SELECT feature_id, ai_classification FROM release_features WHERE release_id IN ('25A','25B')"
    ).fetchall()
    for feat in adopted_features:
        decision = "adopted" if feat['ai_classification'] in ('critical', 'beneficial') else random.choice(["adopted", "deferred", "skipped"])
        actual_effort = round(random.uniform(4, 60), 0)
        actual_impact = round(random.uniform(0.5, 9.0), 1) if decision == "adopted" else 0

        conn.execute(
            "INSERT INTO release_adoption (feature_id, decision, decision_date, rationale, actual_effort, actual_impact) "
            "VALUES (?,?,?,?,?,?)",
            (feat['feature_id'], decision,
             "2025-02-15" if "25a" in feat['feature_id'] else "2025-05-15",
             f"AI classification: {feat['ai_classification']}", actual_effort, actual_impact)
        )

    conn.commit()
    conn.close()
    print(f"Database populated at {DB_PATH}")


if __name__ == "__main__":
    populate_db()
