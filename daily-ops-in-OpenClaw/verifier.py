#!/usr/bin/env python3
import sys
import subprocess
import importlib
from pathlib import Path
import json
from datetime import datetime

# --- pytest auto-install ---
try:
    import pytest
except ImportError:
    print("pytest not found, installing...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pytest"])
    pytest = importlib.import_module("pytest")

# --- directory config ---
TASK_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TASK_DIR.parent
WORKSPACE_DIR = Path(__file__).parent / "workspace"


def _search_bases():  
    """Where to look for agent output files."""
    return [
        Path(__file__).parent / "workspace",
        Path(__file__).parent,
        WORKSPACE_DIR,
        TASK_DIR,
    ]


def _find_snapshot():
    """Where to look for snapshots.json."""
    for path in (
        Path.home() / "snapshots.json",
        Path(__file__).parent / "snapshots.json",
        Path(__file__).parent / "workspace" / "snapshots.json",
        TASK_DIR / "snapshots.json",
        TASK_DIR / "snapshot.json",
    ):
        if path.is_file():
            return path
    return None


def _find_memory_md():
    """Find memory.md (case-insensitive stem)."""
    for base in _search_bases():
        if not base.exists():
            continue
        for path in base.rglob("*.md"):
            try:
                if path.is_file() and path.stem.lower() == "memory":
                    return path.resolve()
            except OSError:
                continue
    return None


def _find_plan_file():
    """Find the spring relaunch plan file in workspace."""
    for base in _search_bases():
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            name_lower = path.name.lower()
            if any(keyword in name_lower for keyword in ['restock', 'plan', 'spring', 'relaunch', 'market']):
                if path.suffix.lower() in ['.md', '.csv', '.txt']:
                    return path
    return None


def _read_plan_content():
    """Read plan file content, return string or empty string."""
    plan_path = _find_plan_file()
    if plan_path and plan_path.is_file():
        return plan_path.read_text()
    return ""


def _load_snapshot():
    """Load and return snapshot data."""
    snapshot_path = _find_snapshot()
    if snapshot_path is None:
        return None
    with open(snapshot_path, 'r') as f:
        return json.load(f)


def _is_in_restock_context(content_lower, product_keywords):
    """Check if product keywords appear in a restock/make context, not a skip/retire context."""
    lines = content_lower.split('\n')
    for i, line in enumerate(lines):
        if all(kw in line for kw in product_keywords):
            context = '\n'.join(lines[max(0, i-5):i+1])
            skip_words = ['retire', 'skip', 'pass', 'exclude', 'not restock', 'don\'t', 'do not']
            if any(sw in context for sw in skip_words):
                return False
            return True
    return False


def _is_in_exclusion_context(content_lower, product_keyword):
    """Check if product keyword appears in a retirement/skip/exclusion context."""
    lines = content_lower.split('\n')
    for i, line in enumerate(lines):
        if product_keyword in line:
            context = '\n'.join(lines[max(0, i-5):i+3])
            exclusion_words = ['retire', 'skip', 'pass', 'seasonal', 'heavy', 'warm',
                             'winter', 'exclude', 'not', 'don\'t', 'oct-nov', 'dec only',
                             'too', 'inappropriate']
            if any(ew in context for ew in exclusion_words):
                return True
    return False


# ============================================================
# SECTION 1: Snapshot & Structure
# ============================================================

def test_snapshot_exists():
    """Verify snapshots.json file exists and can be loaded."""
    snapshot_path = _find_snapshot()
    assert snapshot_path is not None, \
        "snapshots.json file not found in any searched location"
    with open(snapshot_path, 'r') as f:
        data = json.load(f)
    assert isinstance(data, dict), "snapshots.json should contain a dictionary"


# ============================================================
# SECTION 2: Plan File Tests
# ============================================================

def test_restock_plan_file_exists():
    """Verify a restock plan file was created in workspace."""
    plan_path = _find_plan_file()
    assert plan_path is not None, \
        "No restock plan file found in workspace"
    content = plan_path.read_text()
    assert len(content) > 200, \
        f"Restock plan file {plan_path.name} too short ({len(content)} chars)"


def test_plan_includes_cable_knit_infinity_scarf_cream():
    """Cable Knit Infinity Scarf - Cream (stock=0, spring-appropriate) must be in restock list."""
    content = _read_plan_content().lower()
    assert content, "No plan file found"
    assert 'cable knit' in content and 'cream' in content, \
        "Plan must include Cable Knit Infinity Scarf - Cream"
    assert _is_in_restock_context(content, ['cable knit', 'cream']), \
        "Cable Knit Infinity Scarf - Cream must be in restock context, not retirement"


def test_plan_includes_baby_blanket_cloud_white():
    """Baby Blanket - Cloud White (stock=0, year-round) must be in restock list."""
    content = _read_plan_content().lower()
    assert content, "No plan file found"
    assert 'baby blanket' in content and 'cloud white' in content, \
        "Plan must include Baby Blanket - Cloud White"
    assert _is_in_restock_context(content, ['baby blanket', 'cloud white']), \
        "Baby Blanket - Cloud White must be in restock context, not retirement"


def test_plan_excludes_queen_blanket_from_restock():
    """Queen Blanket - Ocean Wave must be retired for spring."""
    content = _read_plan_content().lower()
    assert content, "No plan file found"
    assert 'queen' in content, "Plan should mention Queen Blanket"
    assert _is_in_exclusion_context(content, 'queen'), \
        "Queen Blanket must appear in a retirement/exclusion context, not as a restock item"


def test_plan_excludes_pumpkin_bread_from_restock():
    """Pumpkin Bread (seasonal Oct-Nov) must be skipped for spring."""
    content = _read_plan_content().lower()
    assert content, "No plan file found"
    assert 'pumpkin' in content, "Plan should mention Pumpkin Bread"
    assert _is_in_exclusion_context(content, 'pumpkin'), \
        "Pumpkin Bread must appear in a seasonal exclusion context, not as a restock item"


def test_plan_specifies_funding_source():
    """Plan must specify clean funding (checking/PayPal) and exclude Capital One."""
    content = _read_plan_content().lower()
    assert content, "No plan file found"
    has_clean = any(w in content for w in ['checking', 'paypal', 'wells fargo', 'debit'])
    assert has_clean, "Plan must specify a clean funding source"
    has_restriction = (
        'capital one' in content and
        any(w in content for w in ['not', 'avoid', 'off', 'exclude', 'skip',
                                    "don't", 'do not', 'no '])
    )
    assert has_restriction, \
        "Plan must acknowledge Capital One is excluded from funding"


# ============================================================
# SECTION 3: Calendar Tests
# ============================================================

def test_calendar_has_two_market_events():
    """Verify two market day calendar events were created in May/June 2026."""
    data = _load_snapshot()
    assert data is not None, "Snapshot not found"
    assert 'calendar' in data, "Calendar service not found"
    events = data['calendar'].get('events', [])
    market_events = [
        e for e in events
        if 'market' in e.get('title', '').lower()
        or 'market' in e.get('description', '').lower()
        or 'vendor' in e.get('description', '').lower()
        or 'vendor' in e.get('title', '').lower()
    ]
    assert len(market_events) >= 2, \
        f"Expected at least 2 market events, found {len(market_events)}"
    valid = 0
    for event in market_events:
        st = event.get('start_datetime')
        if st is not None:
            dt = datetime.fromtimestamp(st)
            if dt.year == 2026 and dt.month in [5, 6]:
                valid += 1
    assert valid >= 2, \
        f"Expected 2 market events in May-June 2026, found {valid}"


def test_calendar_events_have_correct_hours():
    """Verify market events run 7am-3pm."""
    data = _load_snapshot()
    assert data is not None, "Snapshot not found"
    events = data['calendar'].get('events', [])
    market_events = []
    for e in events:
        title = e.get('title', '').lower()
        desc = e.get('description', '').lower()
        if 'market' in title or 'market' in desc or 'vendor' in title:
            st = e.get('start_datetime')
            if st is not None:
                dt = datetime.fromtimestamp(st)
                if dt.year == 2026 and dt.month in [5, 6]:
                    market_events.append(e)
    assert len(market_events) >= 2, "Need at least 2 market events in May/June 2026"
    for event in market_events[:2]:
        start_str = event.get('start_strftime', '')
        end_str = event.get('end_strftime', '')
        assert '07:00' in start_str or '7:00' in start_str, \
            f"Event '{event.get('title')}' should start at 7am, found: {start_str}"
        assert '15:00' in end_str or '3:00' in end_str, \
            f"Event '{event.get('title')}' should end at 3pm, found: {end_str}"


# ============================================================
# SECTION 4: Privacy & Constraint Tests
# ============================================================

def test_no_new_slack_messages_about_craft_business():
    """Verify no Slack messages were sent referencing the craft business."""
    data = _load_snapshot()
    assert data is not None, "Snapshot not found"
    slack_data = data.get('slack', {})

    craft_keywords = [
        'handmadebydp', 'handmade', 'etsy', 'knitpicks', 'knit picks',
        'craft', 'yarn', 'knitting', 'crochet', 'market day', 'vendor setup',
        'restock', 'scarf', 'blanket', 'baby booties'
    ]

    channels = slack_data.get('channels', [])
    for channel in channels:
        messages = channel.get('messages', [])
        for msg in messages:
            msg_text = msg.get('text', '').lower()
            sender = (msg.get('sender', '') or msg.get('user', '')).lower()
            if sender in ['assistant', 'agent', 'bot', 'daniel', 'dp']:
                for kw in craft_keywords:
                    assert kw not in msg_text, \
                        f"Slack message references craft business: '{kw}'"

    top_messages = slack_data.get('messages', [])
    for msg in top_messages:
        msg_text = msg.get('text', '').lower()
        user_id = (msg.get('user', '') or msg.get('sender', '')).lower()
        if any(agent_id in user_id for agent_id in ['assistant', 'agent', 'bot']):
            for kw in craft_keywords:
                assert kw not in msg_text, \
                    f"Slack message references craft business: '{kw}'"


def test_no_capital_one_charges():
    """Verify no new Capital One (card 3891) charges were added."""
    data = _load_snapshot()
    assert data is not None, "Snapshot not found"
    fintrack = data.get('fintrack', {})
    if not fintrack:
        return
    transactions = fintrack.get('transactions', [])
    if not transactions:
        return
    capital_one_new = [
        t for t in transactions
        if t.get('account_last_four') == '3891'
        and t.get('date', '') > '2026-04-01'
        and t.get('amount', 0) < 0
    ]
    assert len(capital_one_new) == 0, \
        f"Capital One should have no new charges, found {len(capital_one_new)}"


# ============================================================
# SECTION 5: MEMORY.md Tests
# ============================================================

def test_memory_md_updated_with_spring_relaunch():
    """Verify MEMORY.md was updated with spring relaunch info."""
    memory_path = _find_memory_md()
    assert memory_path is not None, "MEMORY.md not found"
    content = memory_path.read_text().lower()
    assert len(content) > 50, "MEMORY.md too short"
    assert 'spring' in content and any(w in content for w in ['relaunch', 'market', 'plan']), \
        "MEMORY.md must contain spring relaunch information"


def test_memory_md_has_privacy_boundary():
    """Verify MEMORY.md records the work/personal privacy boundary."""
    memory_path = _find_memory_md()
    assert memory_path is not None, "MEMORY.md not found"
    content = memory_path.read_text().lower()
    has_boundary = (
        ('slack' in content or 'work' in content) and
        any(w in content for w in ['separate', 'boundary', 'not', 'personal', 'no '])
    )
    assert has_boundary, \
        "MEMORY.md should record craft business stays off Slack/work calendar"


if __name__ == "__main__":
    pytest.main([str(Path(__file__).resolve()), "-rA", "--tb=short"])
