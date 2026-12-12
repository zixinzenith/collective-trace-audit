"""Run the SQL artifacts against an in-memory fixture or a native extract.

The paper's ``native-extract.json`` (two anonymized rows, expected join, schema
inventory and measured rank-step summaries) was not released.  This module
builds a small synthetic database with the same schema so ``join.sql`` and
``aggregate.sql`` can be executed and checked offline, and also loads a real
JSON extract with the documented shape when one is supplied.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ARTIFACT = Path(__file__).resolve().parent.parent / "artifact"


def _schema():
    return (ARTIFACT / "schema.sql").read_text()


def fixture_rows():
    """Synthetic rows: the rank-1 pair (streams 16/17) and two measured steps."""
    events = [
        # rank 1 record/wait pair sharing (P, 1, 1, 1) on streams 16 and 17.
        ("1", "P", 1, 1, 1, 16, "record", 1415, 10.570895584, 10.570895584, 1, 1),
        ("1", "P", 1, 1, 1, 17, "wait", 1417, 10.570899808, 10.570899808, 0, 1),
    ]
    collectives = []
    for rank in ("0", "1", "2", "3"):
        for step, seqs, size in ((1, (99, 100), 90_494_880), (2, (101, 102), 11_839_488)):
            for seq in seqs:
                # 32 distinct channel IDs per rank-level collective.
                collectives.append((rank, "C", step, seq, size, 32))
    return events, collectives


def load_extract(path):
    """Load events and collectives from a documented JSON extract."""
    data = json.loads(Path(path).read_text())
    events = [tuple(row) for row in data["events"]]
    collectives = [tuple(row) for row in data["collectives"]]
    return events, collectives


def build(conn, extract=None):
    conn.executescript(_schema())
    events, collectives = load_extract(extract) if extract else fixture_rows()
    conn.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", events)
    conn.executemany("INSERT INTO collectives VALUES (?,?,?,?,?,?)", collectives)
    return conn


def run(conn, sql_name):
    return conn.execute((ARTIFACT / sql_name).read_text()).fetchall()


def open_memory(extract=None):
    conn = sqlite3.connect(":memory:")
    return build(conn, extract)
