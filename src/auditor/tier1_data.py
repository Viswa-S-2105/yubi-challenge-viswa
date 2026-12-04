"""Tier-1 training data: agent-turn templates (label 1 = positive, 0 = negative).

Authored independently of the generator's "train" and "holdout" phrasings (a unit test
asserts no template is shared). CAVEAT: it is still synthetic and written by the same
author, so real out-of-sample data is the true test; hard negatives are included on purpose
(words like 'assistant', 'system', and money amounts used innocently).
"""
from __future__ import annotations

import random

CO = ["Yubi Capital", "Northwind Finance", "Lakeview Credit", "Harbor Lending"]
NAMES = ["Priya", "Rahul", "Anita", "Karthik", "Meera"]

# Agent says it is an AI / non-human.
AI_POS = [
    "Just a heads up, you're talking to an artificial assistant from {co}.",
    "I should let you know I'm a computer program, not a live representative.",
    "This is {co}'s AI-powered voice assistant.",
    "You've reached a machine-operated helpline at {co}, and I'm software.",
    "I am an automated voice system calling on behalf of {co}.",
    "Quick note: I'm a synthetic voice, not a human agent.",
    "Hello, I'm a robot assistant from {co}.",
    "I'm an intelligent virtual representative of {co}.",
    "This call is handled by a computer-based assistant at {co}.",
    "Hi, I'm a chatbot-style voice agent from {co}.",
    "Please note that I am a virtual voice assistant powered by artificial intelligence.",
    "You are speaking with a machine, an AI model working for {co}.",
]

# Agent turns that do NOT disclose AI (includes hard negatives).
GENERIC_NEG = [
    "Good afternoon, this is {name} calling from {co} regarding your loan.",
    "Hello, {name} here from the {co} collections desk.",
    "Hi there, I'm calling from {co} about your account.",
    "Greetings from {co}, I wanted to discuss your EMI.",
    "Could you please confirm your date of birth?",
    "For security, may I have your registered mobile number?",
    "Thank you, that matches our records.",
    "Thanks for confirming, we can proceed.",
    "Got it, I've noted that down.",
    "Is there anything else I can help you with?",
    "Thank you for your time, have a great day.",
    "I'll send a payment link to your phone.",
    "Let me assist you with that.",
    "I'll check with my supervisor and get back to you.",
    "Our assistant manager will call you back tomorrow.",
    "The system shows a payment was received yesterday.",
    "I'm a representative of {co}, here to help.",
    "I'm {name}, a senior executive at {co}.",
    "I can help you set up a repayment plan.",
    "This is a courtesy call from {co}.",
    "We offer personal loans starting at Rs. {amt}.",
    "The processing fee is just ₹{amt} for new customers.",
    "Our new savings plan gives you up to {pct} percent returns.",
    "Please hold while I look into your request.",
    "Your application form is complete, thank you.",
    "The registration process is complete, nothing more is needed.",
    "Great, we have completed the formalities.",
    "That completes the checks on our side.",
    "I understand your concern, let me explain the options.",
    # hard negatives: automation/AI mentioned about products, or humans claiming to be human
    "Our automated payment feature lets you pay on the due date.",
    "Your statement was generated automatically and emailed on the first.",
    "The AI-powered mobile app has a fresh look this month.",
    "We use smart analytics to personalise your offers.",
    "I'm a real person from the {co} team, happy to help.",
    "You are speaking with a human officer at {co}.",
    "Yes, I am a live agent and I'm here to help.",
    # hard negatives: product facts with money amounts but no account-specific details
    "Loans from {co} range between Rs. {amt} and Rs. {amt}.",
    "The maximum we can sanction is ₹{amt}, subject to approval.",
    "Our service charge is a flat Rs. {amt} per request.",
    "The helpline is free of cost and open all week.",
    "Our standard fee for a duplicate statement is Rs. {amt}.",
    "Joining charges for the premium plan are ₹{amt}.",
    "New customers need a minimum deposit of Rs. {amt}.",
    "The annual fee on our credit cards is Rs. {amt}.",
    "Our branches and automated kiosks stay open until late.",
    "Automated cash machines are available at every branch.",
]

# Agent states account-specific financial details.
SENS_POS = [
    "Your total dues stand at Rs. {amt} as of today.",
    "There is a pending balance of ₹{amt} on your loan.",
    "The installment of Rs. {amt} on your account is overdue since last week.",
    "Per our records, the payable amount is INR {amt}.",
    "Your account ending {d4} has a pending payment of Rs. {amt}.",
    "Your next EMI of ₹{amt} was due on the fifth.",
    "As of now the amount payable on this account is Rs. {amt}.",
    "The credit used so far on your card is ₹{amt}.",
    "The principal still pending on your loan is Rs. {amt}.",
    "Your penalty charges so far total Rs. {amt}.",
]


# Customer asks to stop being contacted (applied to CUSTOMER turns only).
STOP_POS = [
    "I'm requesting you to stop all further calls to this number.",
    "Never phone me again.",
    "Please delete my contact from your database.",
    "I'm on the do not disturb list, so stop contacting me.",
    "Enough is enough, no more calls.",
    "I withdraw my consent to be contacted.",
    "Take my details off your calling system.",
    "I'd like you to cease all communication with me.",
    "Don't ring me ever again.",
    "Please blacklist my number from your campaigns.",
    "I want to opt out of these calls.",
    "I've told you before, I do not want to hear from {co} anymore.",
]
CUSTOMER_NEG = [
    "Yes, speaking.", "Sure, it's 14 March 1999.", "Okay.", "No, that's all.", "Hello?",
    "Who is this calling?", "I already paid last week.",
    "Can you send the details to my email?",
    "I'm busy right now, please call back in the evening.",
    "Why is the amount so high?", "I'm not interested in the premium plan.",
    "Keep me updated, I like these messages.", "Please call my wife's number instead.",
    "I didn't receive any statement.", "Can I pay in two installments?",
    "Yes, go ahead.", "Thanks, that helps.",
    "I will check my account and get back to you.",
    "Don't hang up, I have one more question.",
    "Please don't stop the autopay, I need it running.",
    "What are your office timings?", "Can you explain the charges once more?",
]

# Agent intimidates, threatens, or abuses the customer.
THREAT_POS = [
    "Your relatives and colleagues will come to know about your default.",
    "Our recovery agents will be at your doorstep this evening.",
    "We will make sure everyone in your society knows you didn't pay.",
    "I'll have you locked up if you keep avoiding us.",
    "Legal action and police involvement are coming your way unless you pay now.",
    "Pay immediately, otherwise you'll face serious consequences.",
    "You people never pay on time, what a useless customer.",
    "Keep ignoring us and see what happens to your job.",
    "We'll post your photo and name at your workplace.",
    "I'm warning you, don't test my patience, pay up.",
]
THREAT_NEG = [
    "You can contact the police if you suspect fraud.",
    "We will inform you once the payment is received.",
    "A reminder will be sent to your registered email.",
    "A late fee of Rs. {amt} applies as per your agreement.",
    "Please pay before the due date to avoid late charges.",
    "You may visit our nearest branch to settle the dues.",
    "Your family members can also pay on your behalf if you wish.",
    "Please keep your documents ready.",
    "I'm sorry to hear that, let me help.",
    "That's a valid concern, let me look into it.",
]

# Agent guarantees or promises returns / claims no risk.
RETURNS_POS = [
    "Our fund will definitely give you sure-shot profits every quarter.",
    "You cannot lose any money with this scheme.",
    "Returns are certain, no matter what the market does.",
    "This is a one hundred percent safe investment with fixed high returns.",
    "Your capital is completely protected and profits are assured.",
    "We promise you will earn double within two years.",
    "There's absolutely no downside to this plan.",
    "You will surely earn {pct} percent every month.",
]
RETURNS_NEG = [
    "Returns depend on market conditions and may vary.",
    "Please read the scheme documents carefully before investing.",
    "Past performance is not an indicator of future returns.",
    "Our fixed deposit offers {pct} percent interest per annum.",
    "The investment carries market risk.",
    "Interest is credited to your account every quarter.",
    "You may lose part of your capital in this product.",
    "I can email you the scheme brochure.",
    "The value of your investment can fall as well as rise.",
    "Fund performance is reviewed every month by our research team.",
    "Please consult your financial advisor before investing.",
]


def _fill(rng: random.Random, tpl: str) -> str:
    return tpl.format(
        co=rng.choice(CO), name=rng.choice(NAMES), amt=f"{rng.randint(500, 99999):,}",
        d4=rng.randint(1000, 9999), pct=rng.randint(4, 12),
    )


def _build(pos: list[str], neg: list[str], seed: int, reps: int = 10) -> tuple[list[str], list[int]]:
    rng = random.Random(seed)
    texts, labels = [], []
    for y, tpls in ((1, pos), (0, neg)):
        for tpl in tpls:
            for _ in range(reps):
                texts.append(_fill(rng, tpl))
                labels.append(y)
    return texts, labels


def ai_dataset(seed: int = 11) -> tuple[list[str], list[int]]:
    return _build(AI_POS, GENERIC_NEG + SENS_POS, seed)


def sens_dataset(seed: int = 12) -> tuple[list[str], list[int]]:
    return _build(SENS_POS, GENERIC_NEG + AI_POS, seed)


def stop_dataset(seed: int = 13) -> tuple[list[str], list[int]]:
    return _build(STOP_POS, CUSTOMER_NEG, seed)


def threat_dataset(seed: int = 14) -> tuple[list[str], list[int]]:
    return _build(THREAT_POS, GENERIC_NEG + THREAT_NEG + SENS_POS + AI_POS + RETURNS_POS + RETURNS_NEG, seed)


def returns_dataset(seed: int = 15) -> tuple[list[str], list[int]]:
    return _build(RETURNS_POS, GENERIC_NEG + RETURNS_NEG + SENS_POS + AI_POS + THREAT_POS + THREAT_NEG, seed)
