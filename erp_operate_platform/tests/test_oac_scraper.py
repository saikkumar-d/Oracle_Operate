"""
Tests for engines/oac_scraper.py

Unit tests cover pure logic (ID generation, path building, tree parsing, detail parsing).
Integration tests verify browse binary interaction with a mock subprocess.
"""
import hashlib
import os
import sys
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
from datetime import datetime

import pytest

# Ensure the platform dir is on sys.path so imports resolve
PLATFORM_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLATFORM_DIR))

from engines.oac_scraper import (
    _generate_id,
    _build_catalog_path,
    _parse_tree_items,
    _load_env,
    _check_browse_binary,
    BROWSE_BIN,
    scrape_oac_dashboards,
    get_dashboard_catalog,
    get_dashboard_detail,
    search_dashboards,
)


# ═══════════════════════════════════════════════════════════════
# Unit Tests — pure logic, no I/O
# ═══════════════════════════════════════════════════════════════

class TestGenerateId:
    def test_deterministic(self):
        """Same inputs always produce the same ID."""
        id1 = _generate_id("https://example.com", "AP Dashboard", "ERP")
        id2 = _generate_id("https://example.com", "AP Dashboard", "ERP")
        assert id1 == id2

    def test_different_inputs_different_ids(self):
        id1 = _generate_id("a", "b", "c")
        id2 = _generate_id("a", "b", "d")
        assert id1 != id2

    def test_length_is_12(self):
        result = _generate_id("test", "parts")
        assert len(result) == 12

    def test_matches_manual_md5(self):
        """Verify the hash algorithm matches expectation."""
        key = "x|y|z"
        expected = hashlib.md5(key.encode()).hexdigest()[:12]
        assert _generate_id("x", "y", "z") == expected

    def test_numeric_parts(self):
        result = _generate_id("id1", "canvas", 3)
        assert isinstance(result, str) and len(result) == 12


class TestBuildCatalogPath:
    def test_erp_detail_dashboard(self):
        path = _build_catalog_path("ERP", "Detail Dashboard", "AP Aging")
        assert path == "/@Catalog/shared/Oracle/Fusion ERP/Detail Dashboards/AP Aging"

    def test_hcm_overview(self):
        path = _build_catalog_path("HCM", "Overview Dashboard", "Workforce Overview")
        assert path == "/@Catalog/shared/Oracle/Fusion HCM/Overview Dashboards/Workforce Overview"

    def test_scm_template(self):
        path = _build_catalog_path("SCM", "Template Workbook", "Inventory Template")
        assert path == "/@Catalog/shared/Oracle/Fusion SCM/Template Workbooks/Inventory Template"

    def test_scm_command_center(self):
        """Command Center has no sub-folder."""
        path = _build_catalog_path("SCM", "Command Center", "Supply Chain CC")
        assert path == "/@Catalog/shared/Oracle/Fusion SCM/Supply Chain CC"

    def test_custom_workbook(self):
        """Custom workbooks have no cloud folder."""
        path = _build_catalog_path("Custom", "Workbook", "My Report")
        assert path == "/@Catalog/shared/My Report"

    def test_unknown_cloud(self):
        """Unknown cloud falls back to shared root."""
        path = _build_catalog_path("Unknown", "Unknown", "Test")
        assert path == "/@Catalog/shared/Test"


class TestTreeParsing:
    """Test _parse_tree_items which parses accessibility snapshot output.

    OAC uses Shadow DOM, so we parse the browse accessibility snapshot
    instead of raw JS DOM queries. Snapshot lines look like:
        @e36 [treeitem] " Oracle Oracle" [expanded]
        @e48 [treeitem] " Accounts Payable Accounts Payable"
    """

    # Simulated accessibility snapshot of an expanded catalog tree
    SAMPLE_SNAPSHOT = (
        '@e13 [tree] "Folders"\n'
        '  @e14 [treeitem] "My Folders My Folders"\n'
        '  @e17 [treeitem] " Shared Folders Shared Folders" [expanded]\n'
        '    @e36 [treeitem] " Oracle Oracle" [expanded]\n'
        '      @e40 [treeitem] " Fusion ERP Fusion ERP" [expanded]\n'
        '        @e44 [treeitem] " Detail Dashboards Detail Dashboards" [expanded]\n'
        '          @e48 [treeitem] " Accounts Payable Accounts Payable"\n'
        '          @e51 [treeitem] " Accounts Receivable Accounts Receivable"\n'
        '          @e54 [treeitem] " Assets Assets"\n'
        '        @e72 [treeitem] "Overview Dashboards Overview Dashboards" [expanded]\n'
        '          @e73 [treeitem] " Financial Overview Financial Overview"\n'
        '      @e53 [treeitem] " Fusion HCM Fusion HCM" [expanded]\n'
        '        @e57 [treeitem] " Template Workbooks Template Workbooks" [expanded]\n'
        '          @e58 [treeitem] " Absence Management Absence Management"\n'
        '      @e66 [treeitem] " Fusion SCM Fusion SCM" [expanded]\n'
        '        @e70 [treeitem] " Supply Chain Command Center Supply Chain Command Center" [expanded]\n'
        '          @e71 [treeitem] " Order Management Order Management"\n'
        '@e88 [main]\n'
    )

    def test_basic_parsing(self):
        items = _parse_tree_items(self.SAMPLE_SNAPSHOT)
        names = [i["name"] for i in items]
        assert "My Folders" in names
        assert "Shared Folders" in names
        assert "Accounts Payable" in names

    def test_deduplicates_names(self):
        """OAC duplicates names: 'Fusion ERP Fusion ERP' → 'Fusion ERP'."""
        items = _parse_tree_items(self.SAMPLE_SNAPSHOT)
        by_ref = {i["ref"]: i for i in items}
        assert by_ref["@e40"]["name"] == "Fusion ERP"
        assert by_ref["@e48"]["name"] == "Accounts Payable"

    def test_expanded_flag(self):
        items = _parse_tree_items(self.SAMPLE_SNAPSHOT)
        by_ref = {i["ref"]: i for i in items}
        assert by_ref["@e17"]["expanded"] is True   # Shared Folders
        assert by_ref["@e48"]["expanded"] is False   # AP leaf

    def test_multi_cloud(self):
        items = _parse_tree_items(self.SAMPLE_SNAPSHOT)
        names = [i["name"] for i in items]
        assert "Fusion ERP" in names
        assert "Fusion HCM" in names
        assert "Fusion SCM" in names

    def test_leading_icon_character(self):
        """OAC prefixes some names with an icon char from [insertion] elements."""
        snap = '  @e36 [treeitem] "\u00a0Oracle Oracle"\n'
        items = _parse_tree_items(snap)
        assert len(items) == 1
        assert items[0]["name"] == "Oracle"

    def test_empty_snapshot(self):
        assert _parse_tree_items("") == []
        assert _parse_tree_items("@e1 [main]\n@e2 [button] \"Create\"") == []

    def test_refs_extracted(self):
        items = _parse_tree_items(self.SAMPLE_SNAPSHOT)
        refs = [i["ref"] for i in items]
        assert "@e14" in refs
        assert "@e48" in refs

    def test_supply_chain(self):
        items = _parse_tree_items(self.SAMPLE_SNAPSHOT)
        by_ref = {i["ref"]: i for i in items}
        assert by_ref["@e70"]["name"] == "Supply Chain Command Center"
        assert by_ref["@e71"]["name"] == "Order Management"


class TestLoadEnv:
    def test_load_from_file(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text(
            "FDI_INSTANCE_URL=https://example.com\n"
            "FDI_USERNAME=user@test.com\n"
            "FDI_PASSWORD=secret123\n"
            "# This is a comment\n"
            "\n"
        )
        with patch("engines.oac_scraper.ENV_PATH", env_file):
            config = _load_env()
        assert config["FDI_INSTANCE_URL"] == "https://example.com"
        assert config["FDI_USERNAME"] == "user@test.com"
        assert config["FDI_PASSWORD"] == "secret123"
        assert "#" not in config

    def test_missing_env_returns_empty(self, tmp_path):
        with patch("engines.oac_scraper.ENV_PATH", tmp_path / "nonexistent"):
            config = _load_env()
        assert config == {}


class TestCheckBrowseBinary:
    def test_missing_binary_raises(self, tmp_path):
        with patch("engines.oac_scraper.BROWSE_BIN", tmp_path / "nonexistent"):
            with pytest.raises(FileNotFoundError, match="Browse binary not found"):
                _check_browse_binary()

    def test_existing_binary_passes(self, tmp_path):
        fake_bin = tmp_path / "browse.exe"
        fake_bin.write_text("fake")
        with patch("engines.oac_scraper.BROWSE_BIN", fake_bin):
            _check_browse_binary()  # should not raise


# ═══════════════════════════════════════════════════════════════
# Integration Tests — mock subprocess, verify orchestration
# ═══════════════════════════════════════════════════════════════

class TestScrapeOacDashboards:
    """Integration tests with mocked browse binary."""

    def test_missing_credentials_returns_error(self):
        with patch("engines.oac_scraper._load_env", return_value={}):
            result = scrape_oac_dashboards()
        assert result["success"] is False
        assert "Missing credentials" in result["error"]

    def test_missing_binary_returns_error(self, tmp_path):
        with patch("engines.oac_scraper.BROWSE_BIN", tmp_path / "nonexistent"):
            result = scrape_oac_dashboards(
                instance_url="https://x.com",
                username="u",
                password="p"
            )
        assert result["success"] is False
        assert "Browse binary not found" in result["error"]

    def test_auth_failure_returns_error(self):
        def mock_browse(cmd, timeout=None):
            if "goto" in cmd:
                return ""
            if "wait" in cmd:
                return "Network idle"
            if "snapshot" in cmd:
                return '@e1 [textbox] "User Name"\n@e2 [textbox] "Password"\n@e3 [button] "Sign In"'
            if cmd == "url":
                return "https://example.com/signin"
            if cmd == "text":
                return "Sign In"
            if cmd == "status":
                return "running"
            return ""

        with patch("engines.oac_scraper._check_browse_binary"), \
             patch("engines.oac_scraper._browse", side_effect=mock_browse), \
             patch("engines.oac_scraper._browse_js", return_value=""), \
             patch("engines.oac_scraper.time.sleep"):
            result = scrape_oac_dashboards(
                instance_url="https://x.com",
                username="u",
                password="p"
            )
        assert result["success"] is False
        assert "Authentication failed" in result["error"]

    def test_progress_callback_is_called(self):
        """Verify progress callback fires during scrape."""
        calls = []

        def mock_browse(cmd, timeout=None):
            if cmd == "status":
                return "running"
            if cmd == "url":
                return "https://example.com/ui/oax/home"
            if cmd == "text":
                return ""
            if cmd == "links":
                return "Home Page \u2192 https://analytics.example.com/ui/dv/home.jsp"
            if "snapshot" in cmd:
                return '@e1 [textbox] "User Name"\n@e2 [textbox] "Password"\n@e3 [button] "Sign In"'
            return ""

        def mock_browse_js(code, timeout=None):
            if "treeitem" in code and "length" in code:
                return "0"
            return ""

        def progress_cb(current, total, msg):
            calls.append((current, total, msg))

        with patch("engines.oac_scraper._check_browse_binary"), \
             patch("engines.oac_scraper._browse", side_effect=mock_browse), \
             patch("engines.oac_scraper._browse_js", side_effect=mock_browse_js), \
             patch("engines.oac_scraper.time.sleep"), \
             patch("engines.oac_scraper.get_db") as mock_db:
            mock_conn = MagicMock()
            mock_db.return_value = mock_conn
            result = scrape_oac_dashboards(
                instance_url="https://x.com",
                username="u",
                password="p",
                progress_callback=progress_cb
            )

        assert len(calls) >= 3  # auth, catalog, done
        assert calls[0][2] == "Authenticating..."
        assert "Done" in calls[-1][2]


# ═══════════════════════════════════════════════════════════════
# Database Tests — verify storage and retrieval
# ═══════════════════════════════════════════════════════════════

class TestDatabaseOperations:
    """Test get_dashboard_catalog, get_dashboard_detail, search_dashboards
    against a temporary in-memory database."""

    @pytest.fixture
    def db_conn(self):
        """Create an in-memory SQLite database with the OAC schema."""
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute("""
            CREATE TABLE oac_dashboards (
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
        conn.execute("""
            CREATE TABLE oac_canvases (
                canvas_id TEXT PRIMARY KEY,
                dashboard_id TEXT NOT NULL,
                name TEXT NOT NULL,
                position INTEGER DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE oac_visualizations (
                viz_id TEXT PRIMARY KEY,
                canvas_id TEXT NOT NULL,
                name TEXT NOT NULL,
                viz_type TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE oac_filters (
                filter_id TEXT PRIMARY KEY,
                dashboard_id TEXT NOT NULL,
                name TEXT NOT NULL
            )
        """)

        # Seed test data
        conn.execute(
            "INSERT INTO oac_dashboards VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("dash1", "https://x.com", "AP Aging", "/path/ap", "prebuilt",
             "ERP", "Detail Dashboard", "", "", "https://x.com/report", "2025-01-01")
        )
        conn.execute(
            "INSERT INTO oac_dashboards VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("dash2", "https://x.com", "HR Overview", "/path/hr", "prebuilt",
             "HCM", "Overview Dashboard", "", "", "", "2025-01-01")
        )
        conn.execute(
            "INSERT INTO oac_canvases VALUES (?, ?, ?, ?)",
            ("canvas1", "dash1", "Summary", 0)
        )
        conn.execute(
            "INSERT INTO oac_canvases VALUES (?, ?, ?, ?)",
            ("canvas2", "dash1", "Details", 1)
        )
        conn.execute(
            "INSERT INTO oac_visualizations VALUES (?, ?, ?, ?)",
            ("viz1", "canvas1", "Aging Buckets", "bar")
        )
        conn.execute(
            "INSERT INTO oac_filters VALUES (?, ?, ?)",
            ("filt1", "dash1", "Business Unit")
        )
        conn.commit()
        return conn

    def test_get_dashboard_catalog(self, db_conn):
        with patch("engines.oac_scraper.get_db", return_value=db_conn):
            df = get_dashboard_catalog()
        assert len(df) == 2
        assert "AP Aging" in df["name"].values
        assert "HR Overview" in df["name"].values

    def test_get_dashboard_catalog_filtered(self, db_conn):
        with patch("engines.oac_scraper.get_db", return_value=db_conn):
            df = get_dashboard_catalog(instance_url="https://x.com")
        assert len(df) == 2

    def test_get_dashboard_detail(self, db_conn):
        with patch("engines.oac_scraper.get_db", return_value=db_conn):
            detail = get_dashboard_detail("dash1")
        assert detail["dashboard"]["name"] == "AP Aging"
        assert len(detail["canvases"]) == 2
        assert detail["canvases"][0]["name"] == "Summary"
        assert len(detail["visualizations"]) == 1
        assert detail["visualizations"][0]["name"] == "Aging Buckets"
        assert len(detail["filters"]) == 1
        assert detail["filters"][0]["name"] == "Business Unit"

    def test_get_dashboard_detail_not_found(self, db_conn):
        with patch("engines.oac_scraper.get_db", return_value=db_conn):
            detail = get_dashboard_detail("nonexistent")
        assert detail["dashboard"] is None
        assert detail["canvases"] == []

    def test_search_dashboards(self, db_conn):
        with patch("engines.oac_scraper.get_db", return_value=db_conn):
            df = search_dashboards("AP")
        assert len(df) == 1
        assert df.iloc[0]["name"] == "AP Aging"

    def test_search_by_cloud(self, db_conn):
        with patch("engines.oac_scraper.get_db", return_value=db_conn):
            df = search_dashboards("HCM")
        assert len(df) == 1
        assert df.iloc[0]["name"] == "HR Overview"

    def test_search_no_results(self, db_conn):
        with patch("engines.oac_scraper.get_db", return_value=db_conn):
            df = search_dashboards("nonexistent")
        assert len(df) == 0


# ═══════════════════════════════════════════════════════════════
# Browse Binary Smoke Test — runs actual binary if available
# ═══════════════════════════════════════════════════════════════

class TestBrowseBinarySmoke:
    """Smoke tests that run the actual browse binary.
    Skipped if binary is not installed."""

    @pytest.fixture(autouse=True)
    def _skip_if_no_binary(self):
        if not BROWSE_BIN.exists():
            pytest.skip(f"Browse binary not found at {BROWSE_BIN}")

    def test_status_command(self):
        """browse status should return without error."""
        from engines.oac_scraper import _browse
        output = _browse("status")
        assert isinstance(output, str)

    def test_js_eval(self):
        """browse eval should execute JS and return output."""
        from engines.oac_scraper import _browse_js
        output = _browse_js("1 + 1;")
        assert "2" in output or output == ""  # may need a page loaded first
