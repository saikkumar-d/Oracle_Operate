"""
ERP Operate Decision Loop
Five-stage AI Decision Loop: SENSE > ASSEMBLE > ANALYZE > DECIDE > MEASURE
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data.schema import get_db, DB_PATH
from data.seed import populate_db
from engines.release import (
    get_releases, scan_release,
    get_adoption_history,
    get_implementation_blueprint
)
from engines.process import (
    get_process_improvements, compare_process_areas
)
from engines.enhancement import get_enhancement_outcomes
from engines.autoresearch import get_benchmark_priors
from engines.fdi_recommender import (
    generate_fdi_recommendations, compute_value_portfolio,
    ACTIVATED_ERP, ACTIVATED_HCM, NOT_ACTIVATED,
)
from data.fdi_client_config import INSTANCE_INFO, ACTIVATED_AREAS, AVAILABLE_NOT_ACTIVATED
from engines.oracle_scraper import (
    scrape_release, get_available_releases, get_last_scrape, get_module_ids_for_cloud
)
import credentials as creds

st.set_page_config(
    page_title="Oracle Cloud ERP - Operate AI",
    page_icon="",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    .main .block-container { padding-top: 0.8rem; max-width: 1500px; }
    .stMetric { background: #f8fafc; padding: 12px; border-radius: 8px; border-left: 4px solid #1B365F; }
    h1 { color: #1B365F; font-size: 2.2rem !important; font-weight: 800 !important; margin-bottom: 0.3rem !important; letter-spacing: -0.02em; }
    h2 { color: #2C5F8A; font-size: 1.2rem !important; }
    h3 { color: #1B365F; font-size: 1.05rem !important; }
    .highlight-box { background: #E8F5E9; padding: 14px; border-radius: 8px; border-left: 4px solid #10B981; margin: 8px 0; }
    .warning-box { background: #FFF3E0; padding: 14px; border-radius: 8px; border-left: 4px solid #D97306; margin: 8px 0; }
    .info-box { background: #E8F0FE; padding: 14px; border-radius: 8px; border-left: 4px solid #3B82F6; margin: 8px 0; }
    .stage-label { font-size: 0.8rem; color: #6B7280; margin-top: 2px; }
</style>
""", unsafe_allow_html=True)

# Inject tab styling via a dedicated block — uses data-testid which is more stable in Streamlit
_TAB_STYLE = """
<style>
    /* ── ALL TABS: shaded style ── */
    [data-baseweb="tab-list"] {
        gap: 5px !important;
        border-bottom: 2px solid #E2E8F0 !important;
    }
    button[data-testid="stTab"] {
        background: #F1F5F9 !important;
        color: #475569 !important;
        font-size: 1.0rem !important;
        font-weight: 600 !important;
        padding: 10px 22px !important;
        border-radius: 8px 8px 0 0 !important;
        border-bottom: 3px solid #E2E8F0 !important;
    }
    button[data-testid="stTab"][aria-selected="true"] {
        background: #1D4ED8 !important;
        color: #FFFFFF !important;
        border-bottom: 3px solid #1D4ED8 !important;
        opacity: 1 !important;
    }
    button[data-testid="stTab"][aria-selected="false"] {
        opacity: 0.6 !important;
    }

    /* ── MAIN TABS override: bigger ── */
    .main-tab-list button[data-testid="stTab"] {
        font-size: 1.2rem !important;
        font-weight: 700 !important;
        padding: 13px 30px !important;
    }
</style>

<script>
// Tag the top-level tab-list so CSS can size it bigger
(function tagMainTabs() {
    function tag() {
        document.querySelectorAll('[data-baseweb="tab-list"]').forEach(function(tl) {
            var depth = 0, el = tl.parentElement;
            while (el) {
                if (el.dataset && el.dataset.testid === 'stTabs') depth++;
                el = el.parentElement;
            }
            if (depth === 1) tl.classList.add('main-tab-list');
        });
    }
    tag();
    new MutationObserver(tag).observe(document.body, {childList: true, subtree: true});
})();
</script>
"""
st.markdown(_TAB_STYLE, unsafe_allow_html=True)

# ── Initialize Database ──
if not os.path.exists(DB_PATH):
    with st.spinner("Initializing database..."):
        populate_db()

# ── First-run credential gate ──
_current_creds = creds.load()
with st.sidebar:
    st.markdown("### FDI Connection")
    if _current_creds.is_complete():
        st.success(f"Connected as {_current_creds.username}")
        st.caption(_current_creds.instance_url)
        if st.button("Edit credentials", use_container_width=True):
            st.session_state["_edit_creds"] = True
    else:
        st.warning("FDI credentials not configured. The Recommend tab needs these to scrape the client instance.")
        st.session_state["_edit_creds"] = True

    if st.session_state.get("_edit_creds"):
        with st.form("fdi_creds_form", clear_on_submit=False):
            st.markdown("**Enter FDI credentials**")
            _client = st.text_input("Client name", value=_current_creds.client_name or "")
            _url = st.text_input(
                "FDI instance URL",
                value=_current_creds.instance_url,
                placeholder="https://<instance>.data.analyticsapps.<region>.ocs.oraclecloud.com",
            )
            _user = st.text_input("Username (email)", value=_current_creds.username)
            _pass = st.text_input("Password", value=_current_creds.password, type="password")
            _submit = st.form_submit_button("Save to Windows Credential Manager", use_container_width=True)
            if _submit:
                if not (_url and _user and _pass):
                    st.error("All three fields are required.")
                elif not creds.keyring_available():
                    st.error("Python `keyring` package not available. Install with `pip install keyring`.")
                else:
                    if creds.save(_url, _user, _pass, _client):
                        st.session_state["_edit_creds"] = False
                        st.success("Saved. Reloading…")
                        st.rerun()
                    else:
                        st.error("Failed to save to keyring.")

# ── Header + Global Release Selector ──
col_title, col_release = st.columns([3, 1])
with col_title:
    st.title("Oracle Cloud ERP - Operate AI")
with col_release:
    releases = get_releases()
    selected_release = st.selectbox(
        "Active Release",
        releases['release_id'].tolist(),
        format_func=lambda x: releases[releases['release_id'] == x].iloc[0]['release_name']
    )

# ══════════════════════════════════════════════════════════════
# FOUR TABS
# ══════════════════════════════════════════════════════════════
tab_sense, tab_assemble, tab_recommend, tab_measure = st.tabs([
    "Sense", "Assemble", "Recommend", "Measure"
])


# ──────────────────────────────────────────────────────────────
# TAB 1: SENSE — What did Oracle ship?
# Raw release data from Oracle. No scores, no classifications.
# ──────────────────────────────────────────────────────────────

def _render_feature_list(features_df):
    """Render features grouped by subcategory (from Oracle XLSX Module column).
    Falls back to module_name if no subcategory data exists."""
    if features_df.empty:
        st.info("No features found. Use 'Fetch from Oracle' above to pull release data.")
        return

    type_counts = features_df['change_type'].value_counts()
    type_labels = {'new': 'New', 'enhanced': 'Enhanced', 'regulatory': 'Regulatory',
                   'deprecated': 'Deprecated', 'removed': 'Removed'}
    summary_parts = [f"**{type_labels.get(t, t)}:** {c}" for t, c in type_counts.items()]
    st.markdown(f"**{len(features_df)} features**  ·  " + "  ·  ".join(summary_parts))

    # Determine grouping: use subcategory if available, else module_name
    df = features_df.copy()
    has_subcategory = 'subcategory' in df.columns and df['subcategory'].notna().any() and (df['subcategory'] != '').any()
    if has_subcategory:
        df['_group'] = df['subcategory'].fillna('').replace('', 'General')
    else:
        df['_group'] = df['module_name']

    for group_name, group in df.groupby('_group', sort=True):
        with st.expander(f"{group_name} ({len(group)})", expanded=False):
            for _, feat in group.iterrows():
                type_color = {'new': '#3B82F6', 'enhanced': '#6B7280', 'regulatory': '#EF4444',
                              'deprecated': '#D97306'}.get(feat['change_type'], '#6B7280')
                doc_link = ""
                if pd.notna(feat.get("doc_url")) and str(feat.get("doc_url", "")).strip():
                    doc_link = (f'&nbsp;<a href="{feat["doc_url"]}" target="_blank" '
                                f'style="font-size:0.75rem; color:#3B82F6; text-decoration:none;">'
                                f'Oracle Docs &#8599;</a>')
                st.markdown(
                    f'<div style="padding:6px 0; border-bottom:1px solid #E5E7EB;">'
                    f'<span style="background:{type_color}; color:white; padding:1px 8px; '
                    f'border-radius:3px; font-size:0.75rem; font-weight:600;">'
                    f'{feat["change_type"].upper()}</span>&nbsp; '
                    f'<b>{feat["title"]}</b>{doc_link}'
                    f'</div>', unsafe_allow_html=True)


with tab_sense:
    st.markdown("##### Oracle Cloud Release Catalog")

    # ── Fetch from Oracle ──
    with st.expander("Fetch release features from Oracle docs", expanded=False):
        col_sel, col_btn = st.columns([2, 1])
        with col_sel:
            available = get_available_releases()
            if not available:
                available = [r['release_id'] for _, r in releases.iterrows()]
            scrape_target = st.selectbox(
                "Release to fetch",
                available,
                index=available.index(selected_release) if selected_release in available else 0,
                key="scrape_release_select"
            )
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            do_scrape = st.button("Fetch from Oracle", type="primary", use_container_width=True)

        last = get_last_scrape(scrape_target) if scrape_target else None
        if last:
            st.caption(f"Last fetched: {last['scrape_date'][:16]} — {last['features_found']} features from {last['areas_scraped']} product areas")

        if do_scrape:
            progress = st.progress(0)
            status_text = st.empty()
            def update_progress(current, total, msg):
                progress.progress(current / max(total, 1))
                status_text.text(msg)
            result = scrape_release(scrape_target, progress_callback=update_progress)
            progress.progress(1.0)
            if result["success"]:
                st.success(f"Fetched {result['total_features']} features across {result['areas_scraped']} product areas.")
                for d in result["details"]:
                    if d["features"] > 0:
                        st.caption(f"  {d['area']}: {d['features']} features ({d['method']})")
                st.rerun()

    # ── Auto-scrape if release has no features ──
    all_features = scan_release(selected_release)
    if all_features.empty:
        with st.spinner(f"No features loaded for {selected_release}. Fetching from Oracle docs..."):
            result = scrape_release(selected_release)
        if result["success"] and result["total_features"] > 0:
            st.rerun()
        else:
            st.warning("No features found on Oracle docs for this release.")

    # Split by cloud group
    cloud_groups = [
        ("Finance",           get_module_ids_for_cloud("fin")),
        ("SCM",               get_module_ids_for_cloud("scm")),
        ("HCM",               get_module_ids_for_cloud("hcm")),
        ("FDI",               get_module_ids_for_cloud("fdi")),
        ("Technical Changes", get_module_ids_for_cloud("tech")),
    ]

    cloud_features = {}
    for name, module_ids in cloud_groups:
        df = all_features[all_features['module_id'].isin(module_ids)] if not all_features.empty else pd.DataFrame()
        cloud_features[name] = df

    sub_tabs = st.tabs([f"{name} ({len(cloud_features[name])})" for name, _ in cloud_groups])

    for tab, (name, _) in zip(sub_tabs, cloud_groups):
        with tab:
            _render_feature_list(cloud_features[name])


# ──────────────────────────────────────────────────────────────
# TAB 2: ASSEMBLE — What does the client have?
# Real data from FDI instance + ERP implementation context.
# ──────────────────────────────────────────────────────────────
with tab_assemble:
    st.markdown("##### Client environment — what's installed and running")

    sub_fdi_env, sub_erp_env, sub_proc = st.tabs([
        "FDI Instance", "ERP Implementation", "Process Baselines"
    ])

    # ── FDI Instance (real data from live instance) ──
    with sub_fdi_env:
        _inst = INSTANCE_INFO
        if _inst.get("instance_id") or _current_creds.instance_url:
            _label = _inst.get("instance_id") or _current_creds.client_name or "FDI"
            _region = _inst.get("region") or "—"
            _pipe = _inst.get("pipeline_schedule") or "not yet scraped"
            st.markdown(
                f'<div class="info-box">'
                f'<b>Live Instance:</b> {_label} ({_region}) · '
                f'Pipeline: {_pipe}'
                f'</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                '<div class="warning-box">'
                '<b>No FDI instance connected yet.</b> Enter credentials in the sidebar, '
                'then run the scraper to populate activated areas and pipeline schedule.'
                '</div>', unsafe_allow_html=True)

        # ── Activated: ERP ──
        erp_config = ACTIVATED_AREAS["ERP"]
        _erp_meta = " · ".join(s for s in [
            f'{len(erp_config["areas"])} areas',
            f'Go-live: {erp_config["go_live"]}' if erp_config.get("go_live") else "",
            f'Admin: {erp_config["admin"]}' if erp_config.get("admin") else "",
        ] if s)
        st.markdown(f'**ERP Analytics** — {_erp_meta}')
        erp_df = pd.DataFrame(erp_config["areas"])
        st.dataframe(erp_df.rename(columns={"offering": "Offering", "area": "Functional Area", "activated": "Activated"}),
                     use_container_width=True, hide_index=True)

        # ── Activated: HCM ──
        st.markdown("---")
        hcm_config = ACTIVATED_AREAS["HCM"]
        _hcm_meta = " · ".join(s for s in [
            f'{len(hcm_config["areas"])} areas',
            f'Go-live: {hcm_config["go_live"]}' if hcm_config.get("go_live") else "",
            f'Admin: {hcm_config["admin"]}' if hcm_config.get("admin") else "",
        ] if s)
        st.markdown(f'**HCM Analytics** — {_hcm_meta}')
        hcm_df = pd.DataFrame(hcm_config["areas"])
        st.dataframe(hcm_df.rename(columns={"offering": "Offering", "area": "Functional Area", "activated": "Activated"}),
                     use_container_width=True, hide_index=True)

        # ── Available but NOT activated ──
        st.markdown("---")
        st.markdown("**Available but Not Activated**")

        # Preview functional areas
        preview_areas = AVAILABLE_NOT_ACTIVATED["Preview Features"]["Functional Areas"]
        ga_areas = AVAILABLE_NOT_ACTIVATED["Generally Available Features"]["Functional Areas"]

        with st.expander(f"Preview Functional Areas ({len(preview_areas)} available)"):
            preview_df = pd.DataFrame(preview_areas)
            st.dataframe(preview_df.rename(columns={"name": "Area", "description": "Description"}),
                         use_container_width=True, hide_index=True)

        with st.expander(f"Generally Available Functional Areas ({len(ga_areas)} available)"):
            ga_df = pd.DataFrame(ga_areas)
            st.dataframe(ga_df.rename(columns={"name": "Area", "description": "Description"}),
                         use_container_width=True, hide_index=True)

        # Preview pipeline features
        preview_pipeline = AVAILABLE_NOT_ACTIVATED["Preview Features"]["Pipeline Features"]
        ga_pipeline = AVAILABLE_NOT_ACTIVATED["Generally Available Features"]["Pipeline Features"]

        with st.expander(f"Pipeline Features ({len(preview_pipeline)} preview, {len(ga_pipeline)} GA)"):
            st.markdown("**Preview:**")
            for f in preview_pipeline:
                st.markdown(f"- {f}")
            st.markdown("**Generally Available:**")
            for f in ga_pipeline:
                st.markdown(f"- {f}")

        # Connectors
        preview_connectors = AVAILABLE_NOT_ACTIVATED["Preview Features"]["Connectors"]
        with st.expander(f"Available Connectors ({len(preview_connectors)} preview)"):
            for c in preview_connectors:
                st.markdown(f"- {c}")

        # Application settings
        app_settings = AVAILABLE_NOT_ACTIVATED["Preview Features"]["Application Settings"]
        with st.expander(f"Application Settings ({len(app_settings)} available)"):
            for s in app_settings:
                st.markdown(f"- {s}")

    # ── ERP Implementation Blueprint (seed data) ──
    with sub_erp_env:
        blueprint = get_implementation_blueprint()
        if not blueprint.empty:
            enabled = blueprint[blueprint['is_enabled'] == 1]
            disabled = blueprint[blueprint['is_enabled'] == 0]

            c1, c2 = st.columns(2)
            c1.metric("Enabled Functional Areas", len(enabled))
            c2.metric("Not Implemented", len(disabled))

            st.dataframe(
                enabled[['area_name', 'module_name', 'implementation_level',
                          'go_live_date', 'transaction_volume_monthly']].rename(columns={
                    'area_name': 'Functional Area', 'module_name': 'Module',
                    'implementation_level': 'Level', 'go_live_date': 'Go-Live',
                    'transaction_volume_monthly': 'Monthly Volume'
                }), use_container_width=True, hide_index=True)

            with st.expander(f"{len(disabled)} areas not implemented"):
                st.dataframe(
                    disabled[['area_name', 'module_name', 'notes']].rename(columns={
                        'area_name': 'Functional Area', 'module_name': 'Module',
                        'notes': 'Notes'
                    }), use_container_width=True, hide_index=True)

            conn = get_db()
            configs = pd.read_sql_query("SELECT * FROM custom_configs ORDER BY risk_level DESC", conn)
            conn.close()
            if not configs.empty:
                with st.expander(f"{len(configs)} custom configurations"):
                    st.dataframe(configs, use_container_width=True, hide_index=True)

    # ── Process Baselines ──
    with sub_proc:
        comparison = compare_process_areas()
        if not comparison.empty:
            fig = px.scatter(
                comparison, x='automation_rate', y='avg_cycle_time_hours',
                size='throughput', color='module_name',
                hover_name='process_name', size_max=40,
                labels={'automation_rate': 'Automation Rate',
                        'avg_cycle_time_hours': 'Avg Cycle Time (hrs)'},
                title="Current Process Landscape"
            )
            fig.update_layout(height=420)
            st.plotly_chart(fig, use_container_width=True)

            st.dataframe(
                comparison[['process_name', 'module_name', 'avg_cycle_time_hours',
                             'target_cycle_time_hours', 'exception_rate',
                             'automation_rate', 'sla_compliance_pct', 'cost_per_transaction',
                             'throughput']].sort_values('sla_compliance_pct'),
                use_container_width=True, hide_index=True)


# ──────────────────────────────────────────────────────────────
# TAB 3: RECOMMEND — Analysis + Recommendations in one place
# Score features, detect issues, deliver adoption plan.
# ──────────────────────────────────────────────────────────────
with tab_recommend:
    st.markdown("##### Analyze & recommend: what to adopt and why")

    sub_fdi_rec = st.container()

    # ── FDI Recommendations ──
    with sub_fdi_rec:
        fdi_result = generate_fdi_recommendations(selected_release)
        fdi_recs = fdi_result['features']
        fdi_summary = fdi_result['summary']

        if not fdi_recs.empty:
            # ═══ PORTFOLIO INVESTMENT SUMMARY ═══
            portfolio = compute_value_portfolio(fdi_recs)

            c1, c2, c3, c4, c5, c6 = st.columns(6)
            c1.metric("3-Year NPV", f"${portfolio['npv_3yr']:,}")
            c2.metric("ROI Multiple",
                       f"{portfolio['roi_multiple']}x" if portfolio.get('roi_multiple') else "N/A")
            c3.metric("Payback",
                       f"Year {portfolio['payback_year']}" if portfolio.get('payback_year') else "N/A")
            c4.metric("Year 1 Value", f"${portfolio['year1_value']:,}")
            c5.metric("Total Investment", f"${portfolio['total_implementation_cost']:,}")
            c6.metric("Quick Wins / Must-Do",
                       f"{fdi_summary['quick_wins']} / {fdi_summary['must_do']}")

            col_chart, col_cats = st.columns([3, 2])

            with col_chart:
                yearly = pd.DataFrame(portfolio['yearly_projection'])
                fig_pv = make_subplots(specs=[[{"secondary_y": True}]])

                fig_pv.add_trace(
                    go.Bar(x=[0], y=[-portfolio['total_implementation_cost']],
                           name='Investment', marker_color='#EF4444',
                           text=[f"  −${portfolio['total_implementation_cost']:,}"],
                           textposition='outside'),
                    secondary_y=False)

                fig_pv.add_trace(
                    go.Bar(x=yearly['year'].tolist(),
                           y=yearly['discounted_value'].tolist(),
                           name='Annual Value (discounted)', marker_color='#1D4ED8',
                           text=[f"  ${v:,}" for v in yearly['discounted_value']],
                           textposition='outside'),
                    secondary_y=False)

                all_yrs = [0] + yearly['year'].tolist()
                all_cum = ([-portfolio['total_implementation_cost']]
                           + yearly['cumulative_npv'].tolist())
                fig_pv.add_trace(
                    go.Scatter(x=all_yrs, y=all_cum,
                               name='Cumulative NPV', mode='lines+markers',
                               line=dict(color='#10B981', width=3),
                               marker=dict(size=8)),
                    secondary_y=True)

                fig_pv.update_layout(
                    title="3-Year Value Projection",
                    height=380, margin=dict(t=40, b=40),
                    xaxis=dict(title="Year", dtick=1),
                    legend=dict(orientation="h", y=-0.2),
                    barmode='relative',
                )
                fig_pv.update_yaxes(title_text="Value ($)", secondary_y=False)
                fig_pv.update_yaxes(title_text="Cumulative NPV ($)", secondary_y=True)
                st.plotly_chart(fig_pv, use_container_width=True)

            with col_cats:
                st.markdown("**Investment by Category**")
                _cat_colors = {
                    'Quick Win': '#3B82F6', 'Must-Do': '#EF4444',
                    'Strategic Investment': '#8B5CF6', 'Incremental': '#6B7280',
                    'Auto-Benefit': '#10B981', 'Monitor': '#94A3B8',
                }
                for cat, data in sorted(
                    portfolio.get('by_roi_category', {}).items(),
                    key=lambda x: x[1]['value'], reverse=True,
                ):
                    cc = _cat_colors.get(cat, '#6B7280')
                    st.markdown(
                        f'<div style="padding:10px 14px; margin:5px 0; '
                        f'border-left:4px solid {cc}; background:#F8FAFC; '
                        f'border-radius:0 6px 6px 0;">'
                        f'<div style="font-weight:700; color:{cc}; '
                        f'font-size:0.95rem;">{cat}</div>'
                        f'<span style="font-size:0.85rem; color:#475569;">'
                        f'{data["count"]} features · '
                        f'<b>${data["value"]:,}/yr</b> · '
                        f'${data["cost"]:,} cost</span>'
                        f'</div>', unsafe_allow_html=True)

                risk = portfolio.get('remediation_risk', 0)
                if risk > 0:
                    st.markdown(
                        f'<div class="warning-box" style="margin-top:12px;">'
                        f'<b>Inaction risk:</b> Skipping deprecations exposes '
                        f'${risk:,} in remediation (4x proactive cost)'
                        f'</div>', unsafe_allow_html=True)

            def _render_rec_card(r, box_class):
                doc_link = ""
                if r.get('doc_url') and str(r['doc_url']).startswith('http'):
                    doc_link = (f'&nbsp;<a href="{r["doc_url"]}" target="_blank" '
                                f'style="font-size:0.75rem; color:#3B82F6;">Oracle Docs &#8599;</a>')

                # Value badges
                value_badge = ""
                if r['annual_value'] > 0:
                    value_badge = (f'<span style="background:#10B981; color:white; padding:2px 8px; '
                                   f'border-radius:3px; font-size:0.75rem; font-weight:600; margin-right:6px;">'
                                   f'${r["annual_value"]:,.0f}/yr</span>')
                roi_badge = ""
                if r['roi_category'] != 'Monitor':
                    roi_colors = {'Quick Win': '#3B82F6', 'Must-Do': '#EF4444',
                                  'Strategic Investment': '#8B5CF6', 'Incremental': '#6B7280'}
                    color = roi_colors.get(r['roi_category'], '#6B7280')
                    roi_badge = (f'<span style="background:{color}; color:white; padding:2px 8px; '
                                 f'border-radius:3px; font-size:0.75rem; font-weight:600; margin-right:6px;">'
                                 f'{r["roi_category"]}</span>')
                effort_badge = ""
                if r['effort_hours'] > 0:
                    effort_badge = (f'<span style="background:#F1F5F9; color:#475569; padding:2px 8px; '
                                    f'border-radius:3px; font-size:0.75rem; margin-right:6px;">'
                                    f'{r["effort_hours"]}h total · ${r["implementation_cost"]:,.0f}</span>')

                # Phase breakdown line
                phase_line = ""
                if r['effort_hours'] > 0:
                    phase_line = (
                        f'<div style="margin-top:8px; padding:8px 12px; background:#F8FAFC; '
                        f'border-radius:4px; font-size:0.8rem; color:#64748B; '
                        f'border-left:3px solid #CBD5E1;">'
                        f'<b>Dev</b> {r["dev_hours"]}h — {r["dev_detail"]}<br>'
                        f'<b>Test</b> {r["test_hours"]}h — {r["test_detail"]}<br>'
                        f'<b>Prod</b> {r["prod_hours"]}h — {r["prod_detail"]}'
                        f'</div>')

                # Value basis citation
                basis_line = ""
                if r.get('value_basis'):
                    basis_line = (
                        f'<div style="margin-top:8px; padding:6px 12px; '
                        f'background:#FFFBEB; border-radius:4px; font-size:0.8rem; '
                        f'color:#92400E; border-left:3px solid #F59E0B;">'
                        f'<b>Value basis:</b> {r["value_basis"]}'
                        f'</div>')

                # Impacted dashboards
                dashboard_line = ""
                db_str = r.get('impacted_dashboards', '') or ''
                if db_str:
                    db_names = [d.strip() for d in db_str.split(',') if d.strip()]
                    if db_names:
                        db_badges = " ".join(
                            f'<span style="background:#EEF2FF; color:#4338CA; '
                            f'padding:2px 8px; border-radius:12px; font-size:0.72rem; '
                            f'margin:2px; display:inline-block;">{d}</span>'
                            for d in db_names)
                        dashboard_line = (
                            f'<div style="margin-top:8px;">'
                            f'<span style="font-size:0.8rem; color:#6B7280; '
                            f'font-weight:600;">Dashboards impacted:</span> '
                            f'{db_badges}</div>')

                st.markdown(
                    f'<div class="{box_class}" style="margin-bottom:14px;">'
                    f'<div style="margin-bottom:6px;">{roi_badge}{value_badge}{effort_badge}{doc_link}</div>'
                    f'<div style="font-size:1.05rem; font-weight:700; margin-bottom:6px;">{r["title"]}</div>'
                    f'<div style="color:#374151; font-size:0.9rem; line-height:1.5;">{r["rationale"]}</div>'
                    f'{basis_line}'
                    f'{dashboard_line}'
                    f'{phase_line}'
                    f'</div>', unsafe_allow_html=True)

            # ═══ DETAILS BY ROI CATEGORY — matches top summary 1:1 ═══
            _CATEGORY_ORDER = [
                ('Must-Do',              'warning-box',   False, "Deprecations & required changes"),
                ('Quick Win',            'highlight-box', False, "Low effort, high value — do these first"),
                ('Strategic Investment', 'info-box',      False, "High value, higher effort — plan deliberately"),
                ('Incremental',          'info-box',      False, "Modest value — adopt when capacity allows"),
                ('Auto-Benefit',         None,            True,  "Enabled automatically — informational"),
                ('Monitor',              None,            True,  "Watch for future impact"),
            ]
            _PRIORITY_RANK = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}

            for cat, box_class, collapse_as_table, subtitle in _CATEGORY_ORDER:
                group = fdi_recs[fdi_recs['roi_category'] == cat]
                if group.empty:
                    continue

                group = (group.assign(_pr=group['priority'].map(_PRIORITY_RANK).fillna(9))
                              .sort_values(['_pr', 'annual_value'], ascending=[True, False])
                              .drop(columns=['_pr']))

                st.markdown("---")
                st.markdown(
                    f"**{cat} ({len(group)})** &nbsp;"
                    f"<span style='color:#64748B; font-size:0.85rem;'>— {subtitle}</span>",
                    unsafe_allow_html=True)

                if collapse_as_table:
                    with st.expander(f"View {len(group)} {cat.lower()} features"):
                        st.dataframe(
                            group[['title', 'subcategory', 'priority', 'effort_hours',
                                   'annual_value', 'who_benefits']].rename(columns={
                                'title': 'Feature', 'subcategory': 'Area',
                                'priority': 'Priority', 'effort_hours': 'Effort (hrs)',
                                'annual_value': 'Annual Value ($)', 'who_benefits': 'Benefits'
                            }),
                            use_container_width=True, hide_index=True)
                else:
                    for _, r in group.iterrows():
                        _render_rec_card(r, box_class)

            # ═══ DASHBOARD IMPACT MAP ═══
            db_map = {}
            for _, r in fdi_recs.iterrows():
                dbs = str(r.get('impacted_dashboards', '') or '')
                if dbs:
                    for db_name in dbs.split(', '):
                        db_name = db_name.strip()
                        if db_name:
                            db_map.setdefault(db_name, []).append({
                                'title': r['title'],
                                'priority': r['priority'],
                                'roi_category': r['roi_category'],
                                'annual_value': r['annual_value'],
                            })

            if db_map:
                st.markdown("---")
                st.markdown(
                    f"**Dashboard Impact Map** — {len(db_map)} dashboards "
                    f"affected this release")

                for db_name in sorted(db_map.keys()):
                    feats = db_map[db_name]
                    total_val = sum(f['annual_value'] for f in feats)
                    header = f"{db_name} — {len(feats)} features"
                    if total_val > 0:
                        header += f" · ${total_val:,}/yr"
                    with st.expander(header):
                        for f in feats:
                            pcolors = {
                                'critical': '#EF4444', 'high': '#10B981',
                                'medium': '#3B82F6', 'low': '#6B7280',
                            }
                            pc = pcolors.get(f['priority'], '#6B7280')
                            val_str = ""
                            if f['annual_value'] > 0:
                                val_str = f" · ${f['annual_value']:,}/yr"
                            st.markdown(
                                f'<div style="padding:4px 0; '
                                f'border-bottom:1px solid #E5E7EB;">'
                                f'<span style="color:{pc}; font-weight:600; '
                                f'font-size:0.8rem;">'
                                f'{f["priority"].upper()}</span> '
                                f'{f["title"]} '
                                f'<span style="color:#6B7280; '
                                f'font-size:0.8rem;">'
                                f'({f["roi_category"]}{val_str})</span>'
                                f'</div>', unsafe_allow_html=True)
        else:
            st.info(f"No FDI features found for {selected_release}. Fetch from Oracle in the Sense tab first.")

    # ── Methodology (collapsible reference) ──
    st.markdown("---")
    with st.expander("How recommendations are scored"):
        st.markdown(
            "Every recommendation is scored using a three-part model: "
            "**feature classification** (what type of change), **effort estimation** (dev → test → prod), "
            "and **value projection** (annual benefit). This page shows the exact rules."
        )

        st.markdown("---")
        st.markdown("**1. Feature Classification**")
        st.markdown(
            "Each release feature is matched against the client's activated FDI functional areas "
            "using keyword mapping. The match determines the category:"
        )
        classification_data = [
            {"Category": "Immediate Value", "Logic": "Feature keywords match an ACTIVATED functional area", "Example": "\"AP Supplier Payment Days\" → client has Accounts Payable active"},
            {"Category": "Gap Opportunity", "Logic": "Feature keywords match a NOT-ACTIVATED area that IS available", "Example": "\"Learning Module update\" → Learning Management is available but not enabled"},
            {"Category": "Platform", "Logic": "No functional area match — applies to the FDI platform itself", "Example": "\"Sandbox framework migration\" → affects all instances"},
            {"Category": "Not Applicable", "Logic": "Matches an area outside the client's scope entirely", "Example": "Feature for a module not in the client's license"},
        ]
        st.dataframe(pd.DataFrame(classification_data), use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("**2. Priority (sort key within each ROI category)**")
        st.markdown(
            "Priority is not the top-level grouping — features are grouped by **ROI category** (see §5). "
            "Within each category, priority is used to order items so the most time-sensitive surface first."
        )
        priority_data = [
            {"Priority": "Critical", "Rule": "Deprecation + Immediate Value", "Meaning": "Breaking change to something the client actively uses"},
            {"Priority": "High", "Rule": "Immediate Value (not deprecation)", "Meaning": "Enhancement that adds value to active analytics"},
            {"Priority": "Medium", "Rule": "Gap Opportunity OR Platform with action required", "Meaning": "New capability to consider, or platform change needing attention"},
            {"Priority": "Low", "Rule": "Platform informational", "Meaning": "No action needed — awareness only"},
        ]
        st.dataframe(pd.DataFrame(priority_data), use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("**3. Effort Estimation (Dev → Test → Prod)**")
        st.markdown("Effort is estimated per feature type, broken into three lifecycle phases:")

        from engines.fdi_recommender import EFFORT_RULES
        effort_rows = []
        for key, rule in EFFORT_RULES.items():
            if rule["dev"] == 0 and rule["test"] == 0:
                continue
            effort_rows.append({
                "Feature Type": key.replace("_", " ").title(),
                "Dev (hrs)": rule["dev"],
                "Test (hrs)": rule["test"],
                "Prod (hrs)": rule["prod"],
                "Total (hrs)": rule["dev"] + rule["test"] + rule["prod"],
                "Cost @ $150/hr": f"${(rule['dev'] + rule['test'] + rule['prod']) * 150:,.0f}",
                "Level": rule["level"],
            })
        st.dataframe(pd.DataFrame(effort_rows), use_container_width=True, hide_index=True)

        st.markdown(
            '<div class="info-box">'
            '<b>Blended rate:</b> $150/hr — covers consultant, client SME, and environment costs. '
            'Adjust in <code>engines/fdi_recommender.py</code> if your practice uses a different rate.<br><br>'
            '<b>Phase ratios:</b> Test is typically 50-70% of Dev effort (regression testing, UAT). '
            'Prod is typically 20-35% of Dev (deployment, monitoring, communication). '
            'These ratios vary by feature complexity.'
            '</div>', unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("**4. Value Projection**")
        st.markdown("Annual value is estimated based on feature category and type:")

        from engines.fdi_recommender import VALUE_RULES
        value_rows = []
        for key, rule in VALUE_RULES.items():
            value_rows.append({
                "Value Type": key.replace("_", " ").title(),
                "Annual Value": f"${rule['annual_value']:,.0f}" if rule['annual_value'] > 0 else "Risk Avoidance",
                "Category": rule["value_type"],
                "Basis": rule["basis"][:150],
            })
        st.dataframe(pd.DataFrame(value_rows), use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("**5. ROI Classification**")
        roi_data = [
            {"ROI Category": "Quick Win", "Rule": "Total effort ≤ 10 hrs AND annual value ≥ $10,000", "Color": "Blue", "Action": "Do first — highest return per hour invested"},
            {"ROI Category": "Must-Do", "Rule": "Deprecation with $0 value but failure risk", "Color": "Red", "Action": "Non-optional — schedule immediately"},
            {"ROI Category": "Strategic Investment", "Rule": "Annual value ≥ $30,000 (any effort)", "Color": "Purple", "Action": "Plan for next quarter — high value justifies effort"},
            {"ROI Category": "Incremental", "Rule": "Positive value below thresholds", "Color": "Gray", "Action": "Bundle with other work — not worth standalone effort"},
            {"ROI Category": "Monitor", "Rule": "No effort required", "Color": "None", "Action": "Informational — no action needed"},
        ]
        st.dataframe(pd.DataFrame(roi_data), use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("**6. ROI Calculation**")
        st.markdown(
            "```\n"
            "Implementation Cost = Total Effort Hours × $150/hr\n"
            "ROI % = (Annual Value / Implementation Cost) × 100\n"
            "Payback Period = Implementation Cost / Annual Value × 12 months\n"
            "```"
        )

        st.markdown("---")
        st.markdown("**7. Client Context Used**")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Activated (from live FDI instance)**")
            activated_list = sorted(ACTIVATED_ERP | ACTIVATED_HCM)
            for a in activated_list:
                st.markdown(f"- {a}")
        with c2:
            st.markdown("**Available but Not Activated**")
            not_activated_sample = sorted(list(NOT_ACTIVATED))[:15]
            for a in not_activated_sample:
                st.markdown(f"- {a}")
            if len(NOT_ACTIVATED) > 15:
                st.caption(f"... and {len(NOT_ACTIVATED) - 15} more")

        st.markdown(
            '<div class="warning-box">'
            '<b>Disclaimer:</b> Effort and value estimates are model-based projections, not actuals. '
            'Effort assumes standard FDI implementation complexity. Actual effort depends on: '
            'number of custom reports affected, semantic model extensions, security complexity, '
            'data volume, and client team availability. Value estimates are based on industry '
            'benchmarks for analyst time savings and should be validated against client-specific metrics.'
            '</div>', unsafe_allow_html=True)



# ──────────────────────────────────────────────────────────────
# TAB 4: MEASURE — Did decisions deliver?
# Only completed outcomes. No backlog, no in-progress items.
# ──────────────────────────────────────────────────────────────
with tab_measure:
    st.markdown("##### Did our decisions deliver?")
    st.markdown('<p class="stage-label">Projected vs actual effort and savings for completed decisions</p>',
                unsafe_allow_html=True)

    # ── Load outcome data ──
    outcomes = get_enhancement_outcomes()
    history = get_adoption_history()
    improvements = get_process_improvements()

    # ── Top-line: how accurate are our projections? ──
    has_outcomes = not outcomes.empty
    has_history = not history.empty

    if has_outcomes or has_history:
        st.markdown("**Projection Accuracy**")
        metric_cols = st.columns(4)
        if has_outcomes:
            metric_cols[0].metric("Effort Accuracy", f"{outcomes['effort_accuracy'].mean():.0%}",
                                   help="Actual / estimated effort")
            metric_cols[1].metric("Savings Accuracy", f"{outcomes['savings_accuracy'].mean():.0%}",
                                   help="Actual / projected savings")
            metric_cols[2].metric("User Satisfaction", f"{outcomes['user_satisfaction'].mean():.1f}/5.0")
        if has_history:
            adopted = history[history['decision'] == 'adopted']
            if not adopted.empty and adopted['actual_effort'].notna().any():
                effort_acc = (adopted['actual_effort'] / adopted['estimated_effort']).mean()
                metric_cols[3].metric("Release Effort Accuracy", f"{effort_acc:.0%}")

    # ── Release adoption: estimated vs actual effort ──
    if has_history:
        st.markdown("---")
        st.markdown("**Release Feature Outcomes**")
        adopted = history[history['decision'] == 'adopted']
        if not adopted.empty and 'actual_effort' in adopted.columns and adopted['actual_effort'].notna().any():
            fig = px.scatter(
                adopted[adopted['actual_effort'].notna()],
                x='estimated_effort', y='actual_effort',
                hover_name='title', color='module_name',
                title="Effort: Estimated vs Actual (adopted features)")
            fig.add_shape(type="line", x0=0, y0=0,
                           x1=adopted['estimated_effort'].max(),
                           y1=adopted['estimated_effort'].max(),
                           line=dict(color="gray", dash="dash"))
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)

            # Show where we over/under-estimated
            adopted_with_actual = adopted[adopted['actual_effort'].notna()].copy()
            adopted_with_actual['effort_delta'] = adopted_with_actual['actual_effort'] - adopted_with_actual['estimated_effort']
            over = adopted_with_actual[adopted_with_actual['effort_delta'] > 0]
            under = adopted_with_actual[adopted_with_actual['effort_delta'] <= 0]

            if not over.empty:
                worst = over.nlargest(3, 'effort_delta')
                st.caption(f"Under-estimated effort on {len(over)} features. Worst: " +
                           ", ".join(f"{r['title'][:40]} (+{r['effort_delta']:.0f}h)" for _, r in worst.iterrows()))

    # ── Enhancement outcomes: projected vs actual savings ──
    if has_outcomes:
        st.markdown("---")
        st.markdown("**Enhancement Savings: Projected vs Actual**")
        fig = px.scatter(
            outcomes, x='projected_annual_savings', y='actual_savings_annual',
            hover_name='title', size='adoption_rate',
            color='user_satisfaction', color_continuous_scale='RdYlGn',
            labels={'projected_annual_savings': 'Projected ($)',
                    'actual_savings_annual': 'Actual ($)'})
        fig.add_shape(type="line", x0=0, y0=0,
                      x1=outcomes['projected_annual_savings'].max(),
                      y1=outcomes['projected_annual_savings'].max(),
                      line=dict(color="gray", dash="dash"))
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)

        # Call out biggest wins and misses
        outcomes_sorted = outcomes.sort_values('savings_accuracy', ascending=False)
        wins = outcomes_sorted[outcomes_sorted['savings_accuracy'] >= 1.0].head(3)
        misses = outcomes_sorted[outcomes_sorted['savings_accuracy'] < 0.8].head(3)

        if not wins.empty:
            st.markdown(
                '<div class="highlight-box"><b>Exceeded projections:</b> ' +
                ", ".join(f"{r['title'][:40]} ({r['savings_accuracy']:.0%})" for _, r in wins.iterrows()) +
                '</div>', unsafe_allow_html=True)
        if not misses.empty:
            st.markdown(
                '<div class="warning-box"><b>Below projections:</b> ' +
                ", ".join(f"{r['title'][:40]} ({r['savings_accuracy']:.0%})" for _, r in misses.iterrows()) +
                '</div>', unsafe_allow_html=True)

    # ── Process improvements — only completed ──
    if not improvements.empty:
        completed = improvements[improvements['status'] == 'implemented']
        if not completed.empty:
            st.markdown("---")
            st.markdown("**Completed Process Improvements**")
            total_projected = completed['projected_savings'].sum()
            total_actual = completed[completed['actual_savings'].notna()]['actual_savings'].sum()
            c1, c2, c3 = st.columns(3)
            c1.metric("Projected", f"${total_projected:,.0f}")
            c2.metric("Realized", f"${total_actual:,.0f}")
            c3.metric("Realization Rate",
                       f"{total_actual / total_projected:.0%}" if total_projected > 0 else "N/A")

            st.dataframe(
                completed[['process_name', 'description', 'improvement_type',
                            'projected_savings', 'actual_savings', 'triggered_by']],
                use_container_width=True, hide_index=True)
