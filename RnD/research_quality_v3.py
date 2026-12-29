"""Research-only utilities; no production imports or orders."""
import numpy as np

def deduplicate(signals, train_end):
    """Collapse identical nonempty directional masks on training data only.
    Keep original masks and aliases for audit; never use OOS for selection.
    """
    if train_end <= 0:
        raise ValueError("train_end must be positive")
    kept, aliases, seen = {}, {}, {}
    for name, (family, buy, sell) in signals.items():
        masks = []
        for side, raw in (("BUY", buy), ("SELL", sell)):
            mask = np.asarray(raw, dtype=bool)
            if mask.ndim != 1 or train_end > len(mask):
                raise ValueError(name)
            key = (side, len(mask), np.packbits(mask[:train_end]).tobytes())
            if not mask[:train_end].any():
                masks.append(np.zeros_like(mask))
            elif key in seen:
                aliases[(name, side)] = seen[key]
                masks.append(np.zeros_like(mask))
            else:
                seen[key] = (name, family)
                masks.append(mask.copy())
        kept[name] = (family, *masks)
    return kept, aliases

def equity_stats(returns_pct):
    """Sequential compounded returns; not a portfolio backtest."""
    x = np.asarray(returns_pct, dtype=float)
    if x.ndim != 1 or not np.isfinite(x).all() or np.any(x <= -100):
        raise ValueError("invalid returns")
    eq = np.r_[1., np.cumprod(1 + x/100)]
    peak = np.maximum.accumulate(eq)
    return {"n": len(x), "return_pct": float((eq[-1]-1)*100),
            "max_drawdown_pct": float(np.max(1-eq/peak)*100)}

def nonoverlap_indices(indices, horizon):
    """Conservative chronological non-overlap; signal at i, exit i+h."""
    if horizon < 1:
        raise ValueError("horizon")
    out, last = [], -1
    for i in sorted(set(int(v) for v in indices)):
        if i < 0: raise ValueError("negative index")
        if i > last:
            out.append(i)
            last = i+horizon
    return np.asarray(out, dtype=int)
