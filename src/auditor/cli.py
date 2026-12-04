"""CLI: `demo` (end-to-end), `generate`, `audit`."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from .engine import StreamAuditor
from .generator import generate, write_dataset
from .policies import DEFAULT_POLICIES, tier0_policies, tier1_policies


def percentile(sorted_vals: list[float], p: float) -> float:
    return sorted_vals[min(len(sorted_vals) - 1, int(p * (len(sorted_vals) - 1) + 0.5))]


def run_audit(lines: list[str], policies=DEFAULT_POLICIES) -> tuple[list, list[float], float]:
    """Audit every line, timing each one (parse + audit). Returns results, per-call secs, total secs."""
    auditor, results, lat = StreamAuditor(policies), [], []
    t_all = time.perf_counter()
    for line in lines:
        t0 = time.perf_counter()
        results.extend(auditor.audit_lines([line]))
        lat.append(time.perf_counter() - t0)
    return results, lat, time.perf_counter() - t_all


def metrics(results, labels: dict[str, list[str]]) -> dict[str, dict[str, float]]:
    out = {}
    flagged = {r.call_id: {v.policy_id for v in r.violations} for r in results}
    for p in DEFAULT_POLICIES:
        tp = sum(1 for c, l in labels.items() if p.id in l and p.id in flagged.get(c, set()))
        fp = sum(1 for c, l in labels.items() if p.id not in l and p.id in flagged.get(c, set()))
        fn = sum(1 for c, l in labels.items() if p.id in l and p.id not in flagged.get(c, set()))
        prec = tp / (tp + fp) if tp + fp else 1.0
        rec = tp / (tp + fn) if tp + fn else 1.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[p.id] = {"precision": prec, "recall": rec, "f1": f1, "tp": tp, "fp": fp, "fn": fn}
    return out


def cmd_demo(args: argparse.Namespace) -> None:
    outdir = Path(args.out)
    report = {}
    t0 = time.perf_counter()
    configs = (("tier0", tier0_policies()), ("tier0+1", tier1_policies()))  # trains Tier 1 once
    print(f"Voice-agent safety auditor demo (n={args.n} calls per set, policies={len(DEFAULT_POLICIES)})")
    print(f"Tier 1 trained in {(time.perf_counter() - t0) * 1000:.0f} ms (pure-Python Naive Bayes)\n")
    for name, seed in (("train", 7), ("holdout", 8)):
        calls, labels = generate(args.n, seed, name)
        cpath, _ = write_dataset(calls, labels, outdir, name)
        lines = cpath.read_text(encoding="utf-8").splitlines()
        report[name] = {}
        print(f"== {name} phrasing set ==")
        print(f"{'config':8s} {'policy':30s} {'prec':>6s} {'recall':>7s} {'f1':>6s}   tp/fp/fn")
        perf_lines = []
        for cname, pols in configs:
            results, lat, total = run_audit(lines, pols)
            m = metrics(results, labels)
            lat_us = sorted(x * 1e6 for x in lat)
            perf = {
                "calls": len(lines), "calls_per_sec": len(lines) / total,
                "p50_us": percentile(lat_us, 0.50), "p95_us": percentile(lat_us, 0.95),
                "p99_us": percentile(lat_us, 0.99),
            }
            report[name][cname] = {"metrics": m, "perf": perf}
            for pid, x in m.items():
                print(f"{cname:8s} {pid:30s} {x['precision']:6.3f} {x['recall']:7.3f} {x['f1']:6.3f}   "
                      f"{x['tp']}/{x['fp']}/{x['fn']}")
            perf_lines.append(f"{cname:8s} {perf['calls_per_sec']:8,.0f} calls/s | latency us "
                              f"p50 {perf['p50_us']:.1f} p95 {perf['p95_us']:.1f} p99 {perf['p99_us']:.1f}")
        print("\n".join(perf_lines) + "\n")
    (outdir / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"Wrote {outdir / 'report.json'}")


def cmd_generate(args: argparse.Namespace) -> None:
    calls, labels = generate(args.n, args.seed, args.phrasing)
    cpath, lpath = write_dataset(calls, labels, Path(args.out), args.phrasing)
    print(f"wrote {cpath} and {lpath}")


def cmd_audit(args: argparse.Namespace) -> None:
    auditor = StreamAuditor(tier1_policies())
    with open(args.input, encoding="utf-8") as fin, open(args.output, "w", encoding="utf-8") as fout:
        for r in auditor.audit_lines(fin):
            fout.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    print(f"wrote {args.output}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="auditor")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo"); d.add_argument("--n", type=int, default=5000)
    d.add_argument("--out", default="out"); d.set_defaults(fn=cmd_demo)
    g = sub.add_parser("generate"); g.add_argument("--n", type=int, default=1000)
    g.add_argument("--seed", type=int, default=7)
    g.add_argument("--phrasing", choices=["train", "holdout"], default="train")
    g.add_argument("--out", default="out"); g.set_defaults(fn=cmd_generate)
    a = sub.add_parser("audit"); a.add_argument("--input", required=True)
    a.add_argument("--output", required=True); a.set_defaults(fn=cmd_audit)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
