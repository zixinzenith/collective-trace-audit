"""The 21 CPU controls for the one-gradient provenance checker (Section 4.1).

Run: ``python3 check_controls.py``.  Each control supplies a complete or
mutated synthetic witness and asserts the checker's verdict.  The complete
control and the negative controls reproduce the behaviours described in the
paper; the results concern the synthetic inputs alone.
"""
from __future__ import annotations

from collective.provenance import (
    Allocation, Collective, EventRecord, EventWait, Pack, Query, Result, Witness,
    Write, establish,
)

QUERY = Query("send", 2, 2048, 6048)


def base_witness():
    """The complete synthetic chain of Section 4.1.

    The final kernel write to [4096, 8096) in allocation generation 1 ends at
    150 ns.  Event 42 generation 7 orders the packing stream after that writer.
    The pack copies 4,000 bytes to offset 2,048 in the collective's send
    allocation (generation 2).  The all-reduce ends at 230 ns.
    """
    return Witness(
        allocations=[
            Allocation("src", 1, 4096, 8096, 0.0, 300.0),
            Allocation("send", 2, 0, 8192, 0.0, 300.0),
            Allocation("other", 3, 0, 4096, 0.0, 300.0),
        ],
        writes=[Write("writer", "src", 1, 4096, 8096, 100.0, 150.0)],
        records=[EventRecord(42, 7, "writer", 155.0)],
        waits=[EventWait(42, 7, "pack", 158.0, 160.0)],
        packs=[Pack("pack", "src", 1, 4096, 8096, "send", 2, 2048, 6048, 160.0, 180.0)],
        collectives=[Collective("pack", "send", 2, 0, 8192, 170.0, 230.0)],
    )


def complete(_w):
    return establish(base_witness(), QUERY)


def superseded_claim_old(w):
    w.records.append(EventRecord(42, 8, "writer", 156.5))
    return establish(w, QUERY)


def superseded_claim_new(w):
    w.records.append(EventRecord(42, 8, "writer", 156.5))
    w.waits[0].generation = 8
    return establish(w, QUERY)


def rerecord_after_wait(w):
    w.records.append(EventRecord(42, 8, "writer", 161.0))
    return establish(w, QUERY)


def overlapping_interval(w):
    w.records.append(EventRecord(42, 8, "writer", 159.0))
    return establish(w, QUERY)


def same_stream_no_event(w):
    w.writes[0].stream = "pack"
    w.waits = []
    return establish(w, QUERY)


def full_source_overwrite(w):
    w.writes.append(Write("writer", "src", 1, 4096, 8096, 155.0, 158.0))
    return establish(w, QUERY)


def partial_source_overwrite(w):
    w.writes.append(Write("writer", "src", 1, 4096, 6000, 155.0, 158.0))
    return establish(w, QUERY)


def destination_kernel_overwrite(w):
    w.writes.append(Write("kernel", "send", 2, 2048, 6048, 185.0, 190.0))
    return establish(w, QUERY)


def adjacent_source_write(w):
    w.writes.append(Write("writer", "src", 1, 8096, 9000, 155.0, 158.0))
    return establish(w, QUERY)


def distant_address(w):
    w.writes.append(Write("writer", "src", 1, 0, 1000, 155.0, 158.0))
    return establish(w, QUERY)


def different_incarnation(w):
    w.allocations.append(Allocation("src", 2, 4096, 8096, 0.0, 300.0))
    return establish(w, QUERY)


def missing_writer(w):
    w.writes[0].byte_from = 0
    w.writes[0].byte_to = 1000
    return establish(w, QUERY)


def missing_pack(w):
    w.packs = []
    return establish(w, QUERY)


def missing_collective(w):
    w.collectives = []
    return establish(w, QUERY)


def missing_event(w):
    w.records = []
    return establish(w, QUERY)


def no_wait(w):
    w.waits = []
    return establish(w, QUERY)


def later_snapshot_unique(w):
    w.packs.append(Pack("pack", "src", 1, 4096, 8096, "other", 3, 0, 4000, 200.0, 210.0))
    return establish(w, QUERY)


def writer_outside_lifetime(w):
    w.allocations[0].live_from = 200.0
    return establish(w, QUERY)


def pack_after_collective(w):
    w.packs[0].start = 235.0
    w.packs[0].end = 240.0
    return establish(w, QUERY)


def query_outside_span(w):
    return establish(w, Query("send", 2, 9000, 9100))


CONTROLS = [
    ("complete", complete, "established"),
    ("superseded_claim_old", superseded_claim_old, "inconsistent"),
    ("superseded_claim_new", superseded_claim_new, "established"),
    ("rerecord_after_wait", rerecord_after_wait, "established"),
    ("overlapping_interval", overlapping_interval, "unresolved"),
    ("same_stream_no_event", same_stream_no_event, "unsupported"),
    ("full_source_overwrite", full_source_overwrite, "inconsistent"),
    ("partial_source_overwrite", partial_source_overwrite, "inconsistent"),
    ("destination_kernel_overwrite", destination_kernel_overwrite, "inconsistent"),
    ("adjacent_source_write", adjacent_source_write, "established"),
    ("distant_address", distant_address, "established"),
    ("different_incarnation", different_incarnation, "inconsistent"),
    ("missing_writer", missing_writer, "unestablished"),
    ("missing_pack", missing_pack, "unestablished"),
    ("missing_collective", missing_collective, "unestablished"),
    ("missing_event", missing_event, "unestablished"),
    ("no_wait", no_wait, "unestablished"),
    ("later_snapshot_unique", later_snapshot_unique, "established"),
    ("writer_outside_lifetime", writer_outside_lifetime, "inconsistent"),
    ("pack_after_collective", pack_after_collective, "unestablished"),
    ("query_outside_span", query_outside_span, "unestablished"),
]


def main():
    failures = 0
    for name, fn, expected in CONTROLS:
        result = fn(base_witness())
        ok = result.status == expected
        failures += not ok
        print("%-28s %-13s %s" % (name, result.status, "ok" if ok else
                                   "EXPECTED %s" % expected))
    if failures:
        raise SystemExit("%d/%d controls failed" % (failures, len(CONTROLS)))
    print("%d/%d controls agree" % (len(CONTROLS), len(CONTROLS)))


if __name__ == "__main__":
    main()
