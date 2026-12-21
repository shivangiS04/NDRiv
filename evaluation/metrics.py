from collections import Counter, defaultdict


def prf(pairs: list[tuple[str, str]]) -> dict:
    """pairs of (gold, predicted). Per-class precision/recall/F1 + macro/accuracy + confusion matrix."""
    labels = sorted({g for g, _ in pairs} | {p for _, p in pairs})
    cm = defaultdict(Counter)
    for g, p in pairs:
        cm[g][p] += 1
    per = {}
    for l in labels:
        tp = cm[l][l]
        fp = sum(cm[g][l] for g in labels if g != l)
        fn = sum(cm[l][p] for p in labels if p != l)
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        per[l] = {"precision": round(pr, 3), "recall": round(rc, 3), "f1": round(2 * pr * rc / (pr + rc), 3) if pr + rc else 0.0,
                  "support": sum(cm[l].values())}
    acc = sum(1 for g, p in pairs if g == p) / len(pairs) if pairs else 0
    gold_labels = [l for l in labels if per[l]["support"]]
    return {"accuracy": round(acc, 4), "macro_f1": round(sum(per[l]["f1"] for l in gold_labels) / max(len(gold_labels), 1), 4),
            "per_class": per, "confusion": {g: dict(cm[g]) for g in labels if g in cm}, "n": len(pairs)}


def rate(flags: list[bool]) -> dict:
    return {"pass": sum(flags), "total": len(flags), "rate": round(sum(flags) / len(flags), 4) if flags else None}


def group_acc(rows: list[dict], key: str, field: str = "action_ok") -> dict:
    g = defaultdict(list)
    for r in rows:
        g[r[key]].append(r[field])
    return {k: rate(v) for k, v in sorted(g.items())}
