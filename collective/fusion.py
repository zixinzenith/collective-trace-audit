"""Synthetic four-rank fusion replay (Section 4.2).

The fixture has four ranks and two gradients per rank.  The first gradient is
ready at 19.50 or 24.90 ms and the second at 25.00 ms.  Split schedules two
serial 8.00 ms collectives; fused waits for the second gradient and takes
12.00 ms.
"""
from __future__ import annotations

from dataclasses import dataclass

FIRST_EARLY = 19.50
FIRST_LATE = 24.90
SECOND = 25.00
COLLECTIVE = 8.00
FUSED = 12.00
MEAN_FIRST = 21.8625  # mean readiness of the first gradient on each rank


def split_completion(first_readies):
    """Latest first gradient plus two serial collectives."""
    return max(first_readies) + 2 * COLLECTIVE


def fused_completion():
    """Second gradient plus one fused collective."""
    return SECOND + FUSED


def mean_inputs_prediction():
    """Direct dPRO-style prediction for the mean input pair."""
    return max(SECOND, MEAN_FIRST + COLLECTIVE) + COLLECTIVE


def median(values):
    """Conventional even-sample median."""
    ordered = sorted(values)
    n = len(ordered)
    if n % 2:
        return ordered[n // 2]
    return 0.5 * (ordered[n // 2 - 1] + ordered[n // 2])


@dataclass
class Fixture:
    """Rank-local early/late series for the first gradient."""

    late: list  # late[v] = set of step indices where rank v is late

    def all_early(self, step):
        return all(step not in self.late[v] for v in range(len(self.late)))

    def split_times(self, steps):
        return [FIRST_EARLY + 2 * COLLECTIVE if self.all_early(s)
                else FIRST_LATE + 2 * COLLECTIVE for s in range(steps)]


def _late_set(steps, count):
    """Deterministic irregular set of ``count`` step indices in ``0..steps-1``."""
    import hashlib
    keys = sorted(range(steps),
                  key=lambda s: hashlib.sha256(("4rank|%d" % s).encode()).digest())
    return set(keys[:count])


def aligned_fixture(steps=512, all_early=288, ranks=4):
    """A fixture with exactly ``all_early`` steps early on every rank.

    The aligned union of late steps has size ``steps - all_early``; the four
    ranks share the same irregular late set, so independent rotations can grow
    the union and push the all-early fraction below one half.
    """
    late = _late_set(steps, steps - all_early)
    return Fixture([set(late) for _ in range(ranks)])


def summarize(fixture, steps=512):
    split = fixture.split_times(steps)
    fused = fused_completion()
    n_all_early = sum(fixture.all_early(s) for s in range(steps))
    split_total = sum(split)
    fused_total = fused * steps
    return {
        "all_early_steps": n_all_early,
        "all_early_fraction": n_all_early / steps,
        "split_median": median(split),
        "split_mean": split_total / steps,
        "split_total": split_total,
        "fused_median": fused,
        "fused_mean": fused,
        "fused_total": fused_total,
        "fused_saving": split_total - fused_total,
        "median_winner": "split" if median(split) < fused else "fused",
    }


def rotate(series_late, steps, offset):
    return {(s - offset) % steps for s in series_late}


def _shift_offsets(trial, steps, ranks):
    """Independent deterministic per-rank rotations (no all-zero trial)."""
    import hashlib
    offsets = []
    for v in range(ranks):
        digest = hashlib.sha256(("shift|%d|%d" % (trial, v)).encode()).digest()
        offsets.append((int.from_bytes(digest[:4], "big") % steps) or 1)
    return offsets


def shifted_trials(steps=512, trials=200, ranks=4, all_early=288):
    """Independently circular-shift each rank and recompute the median (4.2).

    Every trial rotates each rank's series, preserving rank-local values and
    cyclic order while changing which ranks arrive late together.  The paper
    reports 4-160 all-early steps over 200 trials; the exact range depends on
    the archived fixture adapter, which is not in this release.
    """
    base = aligned_fixture(steps=steps, all_early=all_early, ranks=ranks)
    counts, medians, fused_wins = [], [], 0
    for trial in range(1, trials + 1):
        offsets = _shift_offsets(trial, steps, ranks)
        late = [rotate(base.late[v], steps, offsets[v]) for v in range(ranks)]
        summary = summarize(Fixture(late), steps)
        counts.append(summary["all_early_steps"])
        medians.append(summary["split_median"])
        if summary["median_winner"] == "fused":
            fused_wins += 1
    return {
        "trials": trials,
        "min_all_early": min(counts),
        "max_all_early": max(counts),
        "fused_wins": fused_wins,
        "medians": sorted(set(medians)),
    }


def rank_pattern_table(ranks=4):
    """Every early/late pattern of the ranks at one step (2**ranks rows)."""
    rows = []
    for mask in range(1 << ranks):
        readies = [FIRST_EARLY if (mask >> v) & 1 else FIRST_LATE for v in range(ranks)]
        rows.append((mask, split_completion(readies), fused_completion()))
    return rows
