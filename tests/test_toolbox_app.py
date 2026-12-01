"""House rules for every screen file, plus a smoke run of both tools with no uploads."""

import re
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCREEN_FILES = [ROOT / "app.py", ROOT / "ui.py",
                *sorted((ROOT / "tools").glob("*.py")),
                *sorted((ROOT / "bankrecon").glob("*.py")),
                *sorted((ROOT / "loanrecon").glob("*.py")),
                *sorted((ROOT / "recon").glob("*.py"))]

BANNED_CHARS = re.compile("[–—️☀-➿\U0001f300-\U0001faff]")


@pytest.mark.parametrize("path", SCREEN_FILES, ids=lambda p: p.name)
def test_no_dashes_or_emoji_in_screen_sources(path):
    text = path.read_text(encoding="utf-8")
    hit = BANNED_CHARS.search(text)
    assert hit is None, f"{path.name} contains {hit.group()!r} at offset {hit.start()}"


@pytest.mark.parametrize("path", [ROOT / "app.py", *sorted((ROOT / "tools").glob("*.py"))],
                         ids=lambda p: p.name)
def test_no_sidebar_and_no_page_icon(path):
    text = path.read_text(encoding="utf-8")
    assert "st.sidebar" not in text
    assert "page_icon" not in text


def test_only_the_entry_configures_the_page():
    for path in sorted((ROOT / "tools").glob("*.py")):
        assert "set_page_config" not in path.read_text(encoding="utf-8"), path.name


def _markdown(at) -> str:
    return " ".join(m.value for m in at.markdown)


def test_entry_renders_supplier_recon_by_default():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"))
    # Stand in for a session that already arrived through a signed app link.
    at.session_state["_app_link_until"] = time.time() + 60
    at.run(timeout=60)
    assert not at.exception
    assert "Recon Toolbox" in _markdown(at)
    assert "Upload a Supplier Transactions Report to begin" in _markdown(at)
    assert at.session_state["tool"] == "Supplier Recon"


def test_bank_recon_page_renders_empty_state():
    # AppTest.switch_page hashes the file name, st.Page hashes its url_path, so the
    # page is run directly here; the switcher itself is covered by the browser run.
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "tools" / "bank_recon.py"))
    at.run(timeout=60)
    assert not at.exception
    assert "Upload both files to compare" in _markdown(at)


def test_needed_tiles_count_suppliers_and_lines_separately():
    # Typo Supplier closes in debit by 2c with no payment left to invoice, and
    # Gamma Opening Only is in credit from its opening balance alone, so each
    # supplier tile runs one ahead of its line count.
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "tools" / "supplier_recon.py"))
    at.run(timeout=60)
    at.get("file_uploader")[0].upload(
        "supplier_traps.csv", (ROOT / "tests" / "fixtures" / "supplier_traps.csv").read_bytes(),
        "text/csv").run(timeout=60)
    at.button[0].click().run(timeout=60)
    assert not at.exception
    tiles = dict((label, value) for value, label in re.findall(
        r'tile__v">([^<]*)</div><div class="tile__l">([^<]*)<', _markdown(at)))
    assert tiles["Suppliers in credit"] == "3"
    assert tiles["Payments needed"] == "2"
    assert tiles["Suppliers in debit"] == "2"
    assert tiles["Invoices needed"] == "1"


def test_gate_open_through_the_named_day_only():
    from datetime import date

    from app_link import gate_open

    today = date(2026, 9, 30)
    assert gate_open("2026-09-30", today)
    assert gate_open(" 2026-10-02 ", today)
    assert not gate_open("2026-09-29", today)
    for junk in ("", "yes", "true", "30/09/2026", None):
        assert not gate_open(junk, today), junk


def _entry_with_gate_until(until: str):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"))
    at.secrets["TOOL_GATE_OPEN_UNTIL"] = until
    at.secrets["APP_ORIGIN"] = "https://app.invalid"
    at.run(timeout=60)
    assert not at.exception
    return at


def test_open_date_lets_a_visitor_in_without_a_link():
    from datetime import datetime

    from app_link import SAST

    at = _entry_with_gate_until(datetime.now(SAST).date().isoformat())
    assert "Recon Toolbox" in _markdown(at)


def test_past_date_keeps_the_gate_shut():
    at = _entry_with_gate_until("2000-01-01")
    assert "Recon Toolbox" not in _markdown(at)


def test_loan_recon_page_renders_empty_state():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "tools" / "loan_recon.py"))
    at.run(timeout=60)
    assert not at.exception
    assert "Upload both ledgers" in _markdown(at)
