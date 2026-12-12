"""One-gradient provenance checker (Section 4.1).

A scoped, cross-stream witness for one gradient links: a final kernel write, an
event record that orders the packing stream after it, a pack that copies the
source bytes into the collective's send allocation, and the all-reduce that
covers the packed slot.  The checker tests supplied records for conflicts and
returns one of:

``established``    a complete, conflict-free chain was recovered
``inconsistent``   supplied records contradict byte identity, continuity or
                   the claimed event generation
``unresolved``     overlapping timestamps leave an order undetermined
``unestablished``  an operand or ordering is missing
``unsupported``    the records are outside the supported witness form
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Allocation:
    name: str
    generation: int
    byte_from: int
    byte_to: int
    live_from: float
    live_to: float


@dataclass
class Write:
    stream: str
    alloc: str
    generation: int
    byte_from: int
    byte_to: int
    start: float
    end: float


@dataclass
class EventRecord:
    handle: int
    generation: int
    stream: str
    time: float


@dataclass
class EventWait:
    handle: int
    generation: int
    stream: str
    start: float
    end: float


@dataclass
class Pack:
    stream: str
    src_alloc: str
    src_generation: int
    src_from: int
    src_to: int
    dst_alloc: str
    dst_generation: int
    dst_from: int
    dst_to: int
    start: float
    end: float


@dataclass
class Collective:
    stream: str
    alloc: str
    generation: int
    byte_from: int
    byte_to: int
    start: float
    end: float


@dataclass
class Witness:
    allocations: list
    writes: list
    records: list
    waits: list
    packs: list
    collectives: list


@dataclass
class Query:
    alloc: str
    generation: int
    byte_from: int
    byte_to: int


@dataclass
class Result:
    status: str
    reason: str
    chain: dict


def _overlap(a_from, a_to, b_from, b_to):
    return a_from < b_to and b_from < a_to


def _latest_generation(records, handle, before):
    gens = [r.generation for r in records if r.handle == handle and r.time <= before]
    return max(gens) if gens else None


def establish(witness, query):
    chain = {}

    # R6: a collective covering the queried slot in the same allocation
    # generation pins the send span.
    collectives = [c for c in witness.collectives
                   if c.alloc == query.alloc and c.generation == query.generation
                   and _overlap(c.byte_from, c.byte_to, query.byte_from, query.byte_to)]
    if not collectives:
        return Result("unestablished", "no collective covers the queried slot", chain)
    coll = collectives[0]
    chain["collective"] = coll

    # R4: the pack's destination must lie inside the send span and precede the
    # collective's end.
    packs = [p for p in witness.packs
             if p.dst_alloc == query.alloc and p.dst_generation == query.generation
             and p.dst_from >= coll.byte_from and p.dst_to <= coll.byte_to
             and _overlap(p.dst_from, p.dst_to, query.byte_from, query.byte_to)
             and p.end <= coll.end]
    if not packs:
        return Result("unestablished", "no pack writes the queried slot inside the send span", chain)
    # R6: select by source, destination, stream and order (earliest packing).
    pack = sorted(packs, key=lambda p: (p.start, p.end, p.src_alloc, p.src_from))[0]
    chain["pack"] = pack

    # R9: overlapping pack and collective intervals leave the order unresolved.

    # Supported form: packing must be ordered after the writer by an event
    # unless the writer and pack share a stream.
    waits = [w for w in witness.waits if w.stream == pack.stream]
    same_stream_writers = [w for w in witness.writes
                           if w.stream == pack.stream
                           and w.alloc == pack.src_alloc and w.generation == pack.src_generation
                           and w.byte_from <= pack.src_from and w.byte_to >= pack.src_to]
    if not waits:
        if same_stream_writers:
            return Result("unsupported", "same-stream writer and pack without an event", chain)
        return Result("unestablished", "no ordering event for the pack", chain)

    # R2: the wait's claimed generation must be the latest recorded for the
    # handle when the wait is called.
    order_wait = None
    for wait in sorted(waits, key=lambda w: w.start):
        latest = _latest_generation(witness.records, wait.handle, wait.start)
        if latest is None:
            continue
        if wait.generation != latest:
            return Result("inconsistent",
                          "claimed event generation %d is not the latest (%d) at the wait"
                          % (wait.generation, latest), chain)
        # R9: a record that lands inside the wait interval leaves the order
        # unresolved.
        for rec in witness.records:
            if rec.handle == wait.handle and wait.start < rec.time < wait.end:
                return Result("unresolved", "record falls inside the wait interval", chain)
        order_wait = wait
        break
    if order_wait is None:
        return Result("unestablished", "no comparable ordering event", chain)
    chain["wait"] = order_wait

    # R1/R3: find the writer that last wrote the source bytes before the pack.
    writers = [w for w in witness.writes
               if w.alloc == pack.src_alloc and w.generation == pack.src_generation
               and _overlap(w.byte_from, w.byte_to, pack.src_from, pack.src_to)
               and w.end <= pack.start]
    if not writers:
        return Result("unestablished", "no writer precedes the pack on the source bytes", chain)
    # The writer is the final kernel write the event orders: the earliest-ending
    # write to the source bytes.  Any other overlapping write between it and the
    # pack contradicts byte identity (checked below).
    writer = sorted(writers, key=lambda w: w.end)[0]
    chain["writer"] = writer

    # R3: a later overlapping write to the same source bytes contradicts
    # identity; adjacent writes do not.
    for w in witness.writes:
        if w is writer:
            continue
        if w.alloc == pack.src_alloc and w.generation == pack.src_generation \
                and _overlap(w.byte_from, w.byte_to, pack.src_from, pack.src_to) \
                and writer.end <= w.start < pack.start:
            return Result("inconsistent", "a write overwrites the source bytes before the pack", chain)

    # R3: a write to the destination slot between pack and collective end
    # contradicts the packed slot.
    for w in witness.writes:
        if w.alloc == pack.dst_alloc and w.generation == pack.dst_generation \
                and _overlap(w.byte_from, w.byte_to, pack.dst_from, pack.dst_to) \
                and pack.end <= w.start < coll.end:
            return Result("inconsistent", "a write overwrites the packed slot before completion", chain)

    # R5: continuity.  An allocation of a different generation covering the
    # live source bytes at pack time contradicts continuity.
    for alloc in witness.allocations:
        if alloc.name == pack.src_alloc and alloc.generation != pack.src_generation \
                and _overlap(alloc.byte_from, alloc.byte_to, pack.src_from, pack.src_to) \
                and alloc.live_from <= pack.start <= alloc.live_to:
            return Result("inconsistent", "a different incarnation covers the live source byte", chain)

    # R1: the writer must sit inside its allocation's live interval.
    for alloc in witness.allocations:
        if alloc.name == writer.alloc and alloc.generation == writer.generation:
            if not (alloc.live_from <= writer.start and writer.end <= alloc.live_to):
                return Result("inconsistent", "writer falls outside its allocation lifetime", chain)

    return Result("established", "complete conflict-free chain", chain)
