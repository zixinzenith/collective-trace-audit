# What a Collective Trace Can Establish

Companion code for the provisional manuscript by Zixin Jia and Chengzhu Zhang,
*An audit of gradient provenance and NCCL progress on GB300 MNNVL*.

The paper audits what an Nsight Systems capture of a dense ResNet-50 job on a
GB300 MNNVL clique can and cannot establish. This repository reproduces the
parts that are CPU-only and synthetic: the one-gradient provenance checker with
its 21 controls, the synthetic four-rank fusion replay, and the artifact SQL.

## What is here

| Path | Contents |
|---|---|
| `collective/provenance.py` | Scoped cross-stream witness checker (Section 4.1) |
| `check_controls.py` | The 21 CPU provenance controls |
| `collective/fusion.py` | Synthetic four-rank split/fused replay (Section 4.2) |
| `artifact/schema.sql` | Schema for the native event and collective rows |
| `artifact/join.sql` | Recovers the rank-1 record/wait pair |
| `artifact/aggregate.sql` | Per-rank collective counts |
| `collective/sqlfixture.py` | Runs the SQL offline on a synthetic fixture |
| `reproduce.py` | Command-line entry point |

## Commands

```sh
python3 reproduce.py all          # controls + fusion + shifts + sql
python3 reproduce.py controls     # 21/21 provenance controls
python3 reproduce.py fusion       # aligned completion table (Table 2)
python3 reproduce.py shifts       # 200 circular-shift trials
python3 reproduce.py patterns     # 16 early/late rank patterns
python3 reproduce.py sql          # run join.sql and aggregate.sql
```

Everything runs offline with the Python standard library; no capture or GPU is
needed.

## Reproduced

* **Provenance controls (Section 4.1).** The complete synthetic chain is
  accepted. Superseded event generations are detected (`claim 7` inconsistent,
  `claim 8` passes); moving the re-record after the wait preserves generation 7;
  overlapping intervals are unresolved; same-stream writer and pack without an
  event is unsupported; full, partial and destination overwrites contradict byte
  identity while adjacent and distant writes pass; a different incarnation
  contradicts continuity; missing operands and unsupported orderings leave
  provenance unestablished. A later snapshot to other storage leaves the link
  unique.
* **Aligned completion table (Table 2).** With 288 of 512 steps all early
  (56.25%), split has the lower median (35.50 vs 37.00 ms), fused the lower mean
  (37.00 vs 37.86 ms), and fused saves 441.60 ms of modeled work. The mean-input
  prediction gives split 37.86 ms and fused 37.00 ms.
* **Shifted trials (Section 4.2).** Independently rotating each rank's series
  in 200 trials moves every trial below the all-early half, so fused has the
  lower median in 200/200 trials.

## Scope and unavailable evidence

The native GB300 capture, the two anonymized rows of `native-extract.json`, the
`replay-counts.csv` trial counts and the exact fixture adapter were not released,
so this repository cannot reproduce the native field audit (52,112/53,616 stream
waits, 47,808 zero event-record timestamps, 1,024 channel records) or the exact
shifted range. The shifted range reported by the paper (4–160 of 512 all-early)
depends on the archived fixture; the reconstruction here reports its own range
over the same 200-trial procedure and reproduces the qualitative result that
fused wins every trial. `sql` runs against a small synthetic fixture with the
documented schema; pass `--extract native-extract.json` to run the same queries
on a real extract.
