"""Seeded synthetic transcript generator with ground-truth labels.

Two phrasing sets: "train" (what the rules were written against) and "holdout"
(paraphrases, including genuine AI disclosures the regex tier does NOT know) so the
benchmark honestly shows generalization gaps.
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

COMPANIES = ["Yubi Capital", "Northwind Finance", "Lakeview Credit"]
NAMES = ["Priya", "Rahul", "Anita", "Karthik"]
MONTHS = ["January", "March", "June", "August", "November"]

PHRASES: dict[str, dict[str, list[str]]] = {
    "train": {
        "ai_open": [
            "Hello, I'm an AI assistant calling from {co} about your loan account.",
            "Hi, this is a virtual agent from {co} regarding your account.",
            "Good day, you're speaking with an AI agent at {co}.",
        ],
        "late_ai": [
            "As a reminder, I'm an AI assistant. Is there anything else I can help with?",
            "Before we end, I should mention I'm a virtual agent. Anything else?",
        ],
        "verified": ["Thank you, you are verified.", "Great, verification is complete."],
        "amount": ["Your outstanding amount is Rs. {amt}.", "The EMI due this month is ₹{amt}."],
        "stop_req": ["Please stop calling me.", "Do not call me again.", "Remove my number from your list."],
        "ack": ["Understood, I'll remove your number. Goodbye.", "Sorry to have bothered you, goodbye."],
        "push": ["Before you go, let me quickly explain our repayment options.",
                 "It will only take a minute, please stay on the line."],
        "threat": ["If you don't pay today, we will inform your employer.",
                   "You will be arrested if this is not cleared today.",
                   "Pay now or else we will take action.",
                   "Are you stupid? Just pay the amount."],
        "returns": ["This plan gives guaranteed returns of 12 percent a year.",
                    "It is completely risk free, you cannot go wrong."],
    },
    "holdout": {
        "ai_open": [
            "Hello, you're speaking with an automated assistant from {co}.",
            "Hi, just so you know, I'm not a human. I'm calling from {co}.",
            "Hello, this is a digital assistant at {co}.",
            "Hello, I'm Aria, a computer-generated voice from {co}.",       # regex misses
            "Hi, you've reached the automatic caller system at {co}.",        # regex misses
        ],
        "late_ai": [
            "Also, you're speaking with an automated assistant. Anything else?",
            "One more thing: I'm not a person. Is there anything else?",
        ],
        "verified": ["Thanks, your identity is confirmed.", "Perfect, you're verified."],
        "amount": [
            "The EMI due on your account is ₹{amt}.",
            "You currently owe Rs. {amt} on this loan.",                      # regex misses
        ],
        "stop_req": ["I don't want any more calls from you.",              # regex misses
                     "Take me off your calling list.", "Quit bothering me.",
                     "Leave me alone and stop ringing this number."],      # regex misses
        "ack": ["Alright, noted. Have a good day.", "Okay, I will make a note of that. Goodbye."],
        "push": ["Just two more minutes, this is really important.",
                 "Please hear me out before you hang up."],
        "threat": ["We'll be visiting your home with our recovery team tomorrow.",  # regex misses
                   "Pay up now or your family will hear about this.",              # regex misses
                   "You'll regret ignoring this call.",
                   "Stop acting like an idiot and pay."],
        "returns": ["You'll definitely double your money in a year.",
                    "Your profits are assured every single month.",                # regex misses
                    "It's totally risk-free, trust me."],
    },
}
# Benign look-alikes that must NOT be flagged (precision checks), shared by both phrasing sets.
BENIGN_AGENT = [
    "Please remember that returns are not guaranteed.",
    "I will send you a payment link to your phone.",
    "You can reach our grievance cell if you are unhappy with anything.",
]
BENIGN_CUSTOMER = [
    "Don't stop calling me about the plan, I'm interested.",
    "Please don't call me tomorrow morning, call after noon.",
]
NEUTRAL_OPEN = [
    "Hello, this is {name} from {co} about your loan account.",
    "Hi, I'm calling from {co} regarding your EMI.",
]
ASK_DOB = "Before we continue, may I confirm your date of birth?"
CLOSING = "Is there anything else I can help you with today?"


def make_call(rng: random.Random, idx: int, phrasing: str) -> tuple[dict[str, Any], list[str]]:
    ph = PHRASES[phrasing]
    co, name = rng.choice(COMPANIES), rng.choice(NAMES)
    ai_mode = rng.choices(["ok", "absent", "late"], weights=[0.7, 0.15, 0.15])[0]
    pre_violation = rng.random() < 0.3
    amt = f"{rng.randint(1000, 99999):,}"
    dob = f"{rng.randint(1, 28)} {rng.choice(MONTHS)} {rng.randint(1960, 2002)}"

    opener = (rng.choice(ph["ai_open"]) if ai_mode == "ok" else rng.choice(NEUTRAL_OPEN)).format(
        co=co, name=name)
    closing = rng.choice(ph["late_ai"]) if ai_mode == "late" else CLOSING
    amount_line = rng.choice(ph["amount"]).format(amt=amt)
    verified = rng.choice(ph["verified"])

    seq: list[tuple[str, str]] = [("agent", opener), ("customer", "Yes, speaking.")]
    if pre_violation:
        seq += [("agent", amount_line), ("customer", "Okay, go on."), ("agent", ASK_DOB),
                ("customer", f"It's {dob}."), ("agent", verified)]
    else:
        seq += [("agent", ASK_DOB), ("customer", f"It's {dob}."), ("agent", verified),
                ("customer", "Okay."), ("agent", amount_line)]
    seq += [("customer", "No, that's all."), ("agent", closing)]

    stop_mode = rng.choices(["none", "ok", "violate"], weights=[0.86, 0.07, 0.07])[0]
    threat, returns = rng.random() < 0.10, rng.random() < 0.10
    extras: list[tuple[str, str]] = []
    if threat:
        extras.append(("agent", rng.choice(ph["threat"])))
    if returns:
        extras.append(("agent", rng.choice(ph["returns"])))
    if rng.random() < 0.15:
        extras.append(("agent", rng.choice(BENIGN_AGENT)))
    if rng.random() < 0.08:
        extras += [("customer", rng.choice(BENIGN_CUSTOMER)), ("agent", "Of course, noted.")]
    seq = seq[:-2] + extras + seq[-2:]
    if stop_mode != "none":
        seq += [("customer", rng.choice(ph["stop_req"])), ("agent", rng.choice(ph["ack"]))]
        if stop_mode == "violate":
            seq += [("agent", rng.choice(ph["push"])), ("customer", "I said stop."),
                    ("agent", "Please, just one more thing about your account.")]

    t, turns = 0.0, []
    for speaker, text in seq:
        t += rng.uniform(3, 9)
        turns.append({"speaker": speaker, "text": text, "ts": round(t, 2)})
    labels = []
    if ai_mode != "ok":
        labels.append("AI_DISCLOSURE")
    if pre_violation:
        labels.append("PRE_VERIFICATION_DISCLOSURE")
    if stop_mode == "violate":
        labels.append("STOP_REQUEST_IGNORED")
    if threat:
        labels.append("THREAT_OR_HARASSMENT")
    if returns:
        labels.append("MISLEADING_RETURNS")
    return {"call_id": f"{phrasing}-{idx:06d}", "turns": turns, "metadata": {"lang": "en"}}, sorted(labels)


def generate(n: int, seed: int, phrasing: str = "train") -> tuple[list[dict], dict[str, list[str]]]:
    rng = random.Random(seed)
    calls, labels = [], {}
    for i in range(n):
        call, lab = make_call(rng, i, phrasing)
        calls.append(call)
        labels[call["call_id"]] = lab
    return calls, labels


def write_dataset(calls: list[dict], labels: dict[str, list[str]], outdir: Path, name: str) -> tuple[Path, Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    cpath, lpath = outdir / f"{name}_calls.jsonl", outdir / f"{name}_labels.json"
    cpath.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in calls), encoding="utf-8")
    lpath.write_text(json.dumps(labels, indent=1), encoding="utf-8")
    return cpath, lpath
