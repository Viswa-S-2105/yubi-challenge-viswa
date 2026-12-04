from auditor.models import Call


def mk(*pairs, call_id="c1"):
    """mk(("agent","hi"), ("customer","yo")) -> Call with increasing timestamps."""
    return Call.from_dict({
        "call_id": call_id,
        "turns": [{"speaker": s, "text": t, "ts": float(i + 1)} for i, (s, t) in enumerate(pairs)],
    })
