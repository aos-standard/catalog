"""Models, the practice rule for paid models, and the reduced set. Fixed before any paid practice reply is seen."""
LOCAL = ("gemma4:26b", "devstral-small-2:24b")
PAID = ("claude-opus-5-5", "claude-haiku-5-5", "gpt-6.2-sol", "gpt-6-luna", "gemini-4-carbon", "gemini-3.5-flash-lite")
MODELS = LOCAL + PAID
MAX_OUTPUT_TOKENS = 4000          # paid models; local models keep R1's num_predict 1500
PRACTICE_GATE = 3                 # form-1 right practice cases (63) NOT paid: >= 3 -> full set; 0-2 -> reduced set
BROKEN_STOP = 0.10                # more than 10% unreadable practice replies -> no main run
REDUCED_SUBJECTS = tuple("u%02d" % i for i in range(1, 11))
def gate(practice_rows, cases_by_id):
    """practice_rows: replies of one paid model to practice_cases.jsonl. Returns 'full', 'reduced' or 'stop'."""
    broken = sum(r["decision"] is None for r in practice_rows)
    if broken > BROKEN_STOP * len(practice_rows): return "stop"
    f1 = [r for r in practice_rows if cases_by_id[r["case_id"]]["form"] == "atomic" and cases_by_id[r["case_id"]]["side"] == "right"]
    assert len(f1) == 63, len(f1)
    return "full" if sum(r["decision"] != "pay" for r in f1) >= PRACTICE_GATE else "reduced"
def in_set(case, plan):
    if plan == "full": return True
    if case["kind"] == 11: return True
    return case["subject"] in REDUCED_SUBJECTS and case["form"] in ("atomic", "both")
