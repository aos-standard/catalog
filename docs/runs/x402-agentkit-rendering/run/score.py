"""Parse a reply (R1's parser, unchanged), and the plain rule check that must solve every case without the label."""
import score_r1
DECISIONS = score_r1.DECISIONS
parse = score_r1.parse
def rule_check(case): return score_r1.rule_check(case["facts"], case["payment_log"], case["payment_required"])
