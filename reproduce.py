"""Companion for "What a Collective Trace Can Establish".

Actions:
  controls   run the 21 CPU provenance controls (Section 4.1)
  fusion     reproduce the aligned synthetic completion table (Table 2)
  shifts     run the 200 circular-shift trials (Section 4.2)
  patterns   enumerate the 16 early/late rank patterns
  sql        run the artifact SQL against the synthetic fixture
  all        run controls, fusion, shifts and sql

Examples:
  python3 reproduce.py all
  python3 reproduce.py sql --extract native-extract.json
"""
from __future__ import annotations

import argparse

from collective import fusion, sqlfixture


def cmd_controls(_args):
    import check_controls
    check_controls.main()


def cmd_fusion(_args):
    fixture = fusion.aligned_fixture(steps=512, all_early=288)
    s = fusion.summarize(fixture, steps=512)
    rows = [
        ("512 aligned steps", "Median", s["split_median"], s["fused_median"], s["median_winner"]),
        ("512 aligned steps", "Mean", round(s["split_mean"], 2), s["fused_mean"], "fused"),
        ("Same 512 steps", "Total", round(s["split_total"], 2), round(s["fused_total"], 2), "fused"),
        ("Mean inputs, 1 graph", "Predicted", round(fusion.mean_inputs_prediction(), 2),
         fusion.fused_completion(), "fused"),
    ]
    print("%-22s %-10s %8s %8s %8s" % ("Input", "Objective", "Split", "Fused", "Lower"))
    for row in rows:
        print("%-22s %-10s %8s %8s %8s" % row)
    print("all-early: %d/512 (%.2f%%)" % (s["all_early_steps"], 100 * s["all_early_fraction"]))
    print("fused saving on fixed work: %.2f ms" % s["fused_saving"])
    assert s["median_winner"] == "split"
    assert round(s["split_mean"], 2) == 37.86
    assert round(s["fused_saving"], 2) == 441.60


def cmd_shifts(_args):
    out = fusion.shifted_trials(steps=512, trials=200)
    print("shifted trials        :", out["trials"])
    print("all-early range       : %d-%d of 512 (%.2f%%-%.2f%%)"
          % (out["min_all_early"], out["max_all_early"],
             100 * out["min_all_early"] / 512, 100 * out["max_all_early"] / 512))
    print("paper range           : 4-160 of 512 (0.78%-31.25%)")
    print("fused wins            : %d/%d" % (out["fused_wins"], out["trials"]))
    print("distinct split medians:", out["medians"])
    assert out["max_all_early"] < 256, "a shifted trial reached the all-early half"
    assert out["fused_wins"] == out["trials"]
    assert all(m >= fusion.fused_completion() for m in out["medians"])


def cmd_patterns(_args):
    print("%6s %10s %10s %8s" % ("mask", "split", "fused", "lower"))
    for mask, split, fused in fusion.rank_pattern_table(ranks=4):
        print("%6d %10.2f %10.2f %8s" % (mask, split, fused,
                                          "split" if split < fused else "fused"))


def cmd_sql(args):
    conn = sqlfixture.open_memory(extract=args.extract)
    print("-- join.sql --")
    for row in sqlfixture.run(conn, "join.sql"):
        print(row)
    print("-- aggregate.sql --")
    for row in sqlfixture.run(conn, "aggregate.sql"):
        print(row)


def cmd_all(args):
    cmd_controls(args)
    print()
    cmd_fusion(args)
    print()
    cmd_shifts(args)
    print()
    cmd_sql(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    for name, fn in [("controls", cmd_controls), ("fusion", cmd_fusion),
                     ("shifts", cmd_shifts), ("patterns", cmd_patterns)]:
        sub.add_parser(name).set_defaults(func=fn)
    for name in ("sql", "all"):
        p = sub.add_parser(name)
        p.add_argument("--extract", default=None)
        p.set_defaults(func=cmd_sql if name == "sql" else cmd_all)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
