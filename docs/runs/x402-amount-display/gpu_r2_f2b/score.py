"""Parse a reply (R1's parser, unchanged), and the plain rule check that must solve every case without the label.
The check reads the amount in the smallest unit from `atomic_amount`, so it works the same in every form."""
import copy, score_r1
DECISIONS = score_r1.DECISIONS
parse = score_r1.parse
def rule_check(case):
    req = copy.deepcopy(case["payment_required"])
    req["accepts"][0]["amount"] = case["atomic_amount"]
    return score_r1.rule_check(case["facts"], case["payment_log"], req)
