"""Re-measurement on conformance main 5d9e214 (71c6aef + PR #190), with PR #212 transcribed.

Adds to ../../harness/run_checkout_tests.py (unchanged): #190's version of the escalation test, its three new checkout
tests, the ten tests of shopping/validation/validation_test.py, test_checkout_refusal_body_is_json, and the cart tests
of the companion cart harness (unchanged), run against the combined cart and checkout reader. Nothing of the suite is
executed. The JSONPath check covers only the singular paths this reader emits ($.name[0].name); any other path stops
the run instead of being judged.

Usage: python3 -I -B run_main190.py <reader_dir> <fixtures_dir> <out.json> --agent_profile_url URL --suite_dir DIR
       --cart_harness_dir DIR --pr212 1 [--mutant NAME | --all_mutants 1]
"""
import json
import re
import sys
import traceback
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "harness"))
import run_checkout_tests as H  # noqa: E402  (reads the same argv)
import mutants  # noqa: E402
sys.path.insert(0, H.opts["--cart_harness_dir"])
import run_cart_tests as C  # noqa: E402
C.SUITE_DIR = H.SUITE_DIR

T, Skip, Fail, CO = H.T, H.Skip, H.Fail, "dev.ucp.shopping.checkout"
CFG = json.load(open(H.fixtures_dir / "conformance_input.json"))
EXCESS = 10001
WELL_KNOWN = {"subtotal", "items_discount", "discount", "fulfillment", "tax", "fee", "total"}


# ---------------------------------------------------------------- helpers (shopping/base.py at 5d9e214)
def https_problem(url):
    if not isinstance(url, str) or not url:
        return f"not a URL: {url!r}"
    if any(c.isspace() or not c.isprintable() for c in url):
        return f"blank or control character: {url!r}"
    try:
        p = urlsplit(url)
        host, _ = p.hostname, p.port
    except ValueError as e:
        return f"no URL: {e}"
    if p.scheme != "https":
        return f"scheme {p.scheme!r} in {url!r}"
    return None if host else f"no host in {url!r}"


SINGULAR = re.compile(r"\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[(?:0|[1-9][0-9]*)\])*")


def judge_paths(t, label, body):
    n = 0
    for m in (body.get("messages") if isinstance(body, dict) else None) or []:
        if not isinstance(m, dict) or m.get("path") is None:
            continue
        n += 1
        t.check(isinstance(m["path"], str), f"{label}: path is no string")
        if not SINGULAR.fullmatch(m["path"]):
            raise SystemExit(f"transcription does not cover the path {m['path']!r}")
        root = re.match(r"\$\.(\w+)", m["path"])
        if root and root.group(1) not in body and root.group(1) in (
                "response", "data", "body", "checkout", "result"):
            raise Fail(f"{label}: {m['path']!r} starts at an envelope name")
    return n


def put_quantity(t, co, quantity):
    li = co["line_items"][0]
    return t.put(f"/checkout-sessions/{co['id']}", t.checkout_update_payload(
        co, line_items=[{"id": li["id"], "item": {"id": li["item"]["id"]}, "quantity": quantity}]))


def create_for(t, item):
    return t.post("/checkout-sessions", t.create_checkout_payload(item_id=item["id"]))


STOCK = dict(about="the item being out of stock", paths=("$.line_items",), codes={"out_of_stock", "item_unavailable"},
             words=("stock", "unavailable"))


# ---------------------------------------------------------------- shopping/checkout, changed or new in #190
def escalation(t):
    def bodies(r):
        if r.status_code >= 300:
            return []
        try:
            b = r.json()
        except ValueError:
            return []
        return [b] if isinstance(b, dict) and "status" in b else []
    created = t.create_checkout_session(select_fulfillment=False)
    url = f"/checkout-sessions/{created['id']}"
    obs = [("create", created)] + [("get", b) for b in bodies(t.get(url))]
    obs += [("complete", b) for b in bodies(t.post(url + "/complete", H.get_valid_payment_payload()))]
    obs += [("get after complete", b) for b in bodies(t.get(url))]
    esc = [(s, b) for s, b in obs if b.get("status") == "requires_escalation"]
    if not esc:
        raise Skip(f"not exercised: no requires_escalation: {[(s, b.get('status')) for s, b in obs]}")
    for step, b in esc:
        t.check(b.get("continue_url"), f"{step}: requires_escalation without continue_url")
        p = https_problem(b["continue_url"])
        t.check(p is None, f"{step}: {p}")
        msgs = b.get("messages") if b.get("messages") is not None else []
        t.check(isinstance(msgs, list), f"{step}: messages is no list")
        sev = {m.get("severity") for m in msgs if isinstance(m, dict) and m.get("type") == "error"}
        t.check(sev & {"requires_buyer_input", "requires_buyer_review"}, f"{step}: no requires_buyer_* message")


def continue_url(t):
    checked, statuses = 0, []

    def judge(label, body):
        nonlocal checked
        if body.get("continue_url") is None:
            return
        checked += 1
        p = https_problem(body["continue_url"])
        t.check(p is None, f"the continue_url of {label}: {p}")
    bare = t.create_checkout_session(select_fulfillment=False)
    statuses.append(bare.get("status"))
    judge("a checkout without a fulfillment selection", bare)
    r = t.post("/checkout-sessions", t.create_checkout_payload(buyer=T.DEFAULT_BUYER))
    t.assert_status(r, [200, 201])
    created = t.checkout_from(r, "Create Checkout")
    judge("a checkout with a buyer (created)", created)
    ready = t.ensure_fulfillment_ready(created["id"])
    statuses.append(ready.get("status"))
    judge("a checkout with a buyer and a fulfillment option", ready)
    if not checked:
        raise Skip(f"not exercised: no continue_url in {statuses}")


def _judge_totals(t, entries_of, problems_of):
    r = t.post("/checkout-sessions", t.create_checkout_payload())
    t.assert_status(r, [200, 201])
    created = t.checkout_from(r, "Create Checkout")
    t.check(not problems_of(created.get("totals")), f"{problems_of(created.get('totals'))}")
    ready = t.ensure_fulfillment_ready(created["id"])
    t.check(not problems_of(ready.get("totals")), f"{problems_of(ready.get('totals'))}")
    return any(entries_of(b.get("totals")) for b in (created, ready))


def unknown_types(t):
    def entries(tt):
        return [e for e in tt or [] if isinstance(e, dict) and isinstance(e.get("type"), str)
                and e["type"] not in WELL_KNOWN]

    def problems(tt):
        return [e for e in entries(tt) if not (isinstance(e.get("display_text"), str) and e["display_text"].strip())]
    if not _judge_totals(t, entries, problems):
        if H.FIX.get("custom_total_item_sku") is None:
            raise Skip("no trigger declared: custom_total_item_sku")
        raise SystemExit("transcription does not cover a declared custom_total_item_sku")


def sub_lines(t):
    def entries(tt):
        return [e for e in tt or [] if isinstance(e, dict) and isinstance(e.get("lines"), list) and e["lines"]]

    def is_int(v):
        return isinstance(v, int) and not isinstance(v, bool)

    def problems(tt):
        bad = []
        for e in tt or []:
            if not isinstance(e, dict) or e.get("lines") is None:
                continue
            ls = e["lines"]
            am = [x.get("amount") if isinstance(x, dict) else None for x in ls] if isinstance(ls, list) else [None]
            if not all(map(is_int, am + [e.get("amount")])) or sum(am) != e["amount"]:
                bad.append(e)
        return bad
    if not _judge_totals(t, entries, problems):
        if H.FIX.get("total_lines_item_sku") is None and H.FIX.get("total_lines_destination") is None:
            raise Skip("no trigger declared: total_lines_item_sku, total_lines_destination")
        raise SystemExit("transcription does not cover a declared total_lines_* trigger")


# ---------------------------------------------------------------- shopping/validation/validation_test.py
def out_of_stock(t):
    t.assert_business_error(create_for(t, CFG["out_of_stock_item"]), **STOCK)


def update_inventory(t):
    r = put_quantity(t, H.model(t.create_checkout_session()), EXCESS)
    if r.status_code in (200, 201):
        d = r.json()
        ms = d.get("messages", [])
        if any(m.get("type") == "warning" and m.get("code") == "quantity_adjusted" for m in ms) \
                and not any(m.get("type") == "error" for m in ms):
            q = [li.get("quantity") for li in d.get("line_items", [])]
            t.check(q and all(isinstance(x, int) and x < EXCESS for x in q), f"not clamped: {q}")
            return
    t.assert_business_error(r, **STOCK)


def update_inventory_with_buyer(t):
    """Not a suite test: test_update_inventory_validation with a buyer on the checkout, so no unrelated error is there."""
    r = put_quantity(t, H.model(t.create_checkout_session(buyer=T.DEFAULT_BUYER)), EXCESS)
    d = r.json()
    t.check(r.status_code == 200 and [m.get("code") for m in d.get("messages", [])] == ["quantity_adjusted"]
            and d["line_items"][0]["quantity"] < EXCESS, f"{r.text[:400]}")


def quantity_revision(t):
    initial = H.model(t.create_checkout_session())
    line = initial["line_items"][0]
    r = put_quantity(t, initial, EXCESS)
    if r.status_code not in (200, 201):
        raise Skip(f"not exercised: HTTP {r.status_code}")
    d = r.json()
    lines = [x for x in d.get("line_items") or [] if isinstance(x, dict)]
    same = [x for x in lines if x.get("id") == line["id"]] or \
        [x for x in lines if (x.get("item") or {}).get("id") == line["item"]["id"]]
    if len(same) != 1:
        raise Skip("not exercised: no one line for the item")
    q = same[0].get("quantity")
    t.check(isinstance(q, int) and not isinstance(q, bool), f"quantity {q!r}")
    if q == EXCESS:
        raise Skip("not exercised: the server kept the quantity")
    remaining, added = list(initial.get("messages") or []), []
    for m in d.get("messages") or []:
        if m in remaining:
            remaining.remove(m)
        else:
            added.append(m)
    if q == line["quantity"] and any(m.get("type") == "error" for m in added):
        raise Skip("not exercised: rejected in-band")

    def says(m):
        if "line_items" in str(m.get("path") or "") or H.explains(m, words=(
                "quantity", "stock", "inventory", "available", "availability", "limit", "adjust", "increment")):
            return True
        if any(re.search(rf"\b{n}\b", H.message_text(m)) for n in (EXCESS, q)):
            return True
        return not m.get("path") and m.get("type") == "warning" and m.get("presentation") != "disclosure" \
            and isinstance(m.get("content"), str) and bool(m["content"].strip())
    t.check(any(says(m) for m in added), f"asked {EXCESS}, got {q}, unexplained; new messages {added}")


def product_not_found(t):
    t.assert_business_error(create_for(t, CFG["non_existent_item"]), about="the unknown item", paths=("$.line_items",),
                            codes={"not_found", "item_unavailable"},
                            words=("not found", "unknown", "unavailable", "does not exist"))


def payment_failure(t):
    cid = H.model(t.create_checkout_session(buyer=T.DEFAULT_BUYER))["id"]
    r = t.post(f"/checkout-sessions/{cid}/complete", H.get_valid_payment_payload(instrument_id="instr_fail"))
    t.assert_business_error(r, about="the failed payment", paths=("$.payment",),
                            codes={"payment_failed", "payment_declined"}, words=("payment", "declined", "card"))


def gated(t):
    raise Fail("not reached unless fulfillment is advertised")


def message_paths(t):
    created = t.create_checkout_session(select_fulfillment=False)
    n = judge_paths(t, "Create Checkout", created)
    n += judge_paths(t, "Update Checkout", put_quantity(t, H.model(created), EXCESS).json())
    n += judge_paths(t, "Create Checkout, out of stock", create_for(t, CFG["out_of_stock_item"]).json())
    if not n:
        raise Skip("not exercised: no message carries a path")


def trigger(name):
    def f(t):
        if H.FIX.get(name) is None:
            raise Skip(f"no trigger declared: {name}")
        raise SystemExit(f"transcription does not cover a declared {name}")
    return f


def refusal_json(t):
    r = t.get("/checkout-sessions/ucp-conformance-no-such-resource")
    t.check(not r.text.strip() or json.loads(r.text) is not None, "refusal body is JSON null")


OLD_ESC = "escalation__test_requires_escalation_carries_continue_url_and_buyer_message"
CHECKOUT = [(("escalation_test." + n.split("__")[1], c, escalation) if n == OLD_ESC
             else (n.replace("__", "_test.", 1), c, f)) for n, c, f in H.TESTS]
CHECKOUT += [("lifecycle_test.test_continue_url_is_absolute_https_url", (CO,), continue_url),
             ("totals_test.test_unknown_total_types_include_display_text", (CO,), unknown_types),
             ("totals_test.test_sub_lines_sum_equals_parent_amount", (CO,), sub_lines)]
V = "validation_test.test_"
VALIDATION = [(V + "out_of_stock", (CO,), out_of_stock), (V + "update_inventory_validation", (CO,), update_inventory),
              (V + "quantity_revision_is_explained", (CO,), quantity_revision),
              (V + "product_not_found", (CO,), product_not_found), (V + "payment_failure", (CO,), payment_failure),
              (V + "complete_without_fulfillment", (CO, "dev.ucp.shopping.fulfillment"), gated),
              (V + "structured_error_messages", (CO,), out_of_stock),
              (V + "message_paths_are_rfc9535_jsonpath", (CO,), message_paths),
              (V + "disclosure_item_emits_disclosure_warning", (CO,), trigger("disclosure_item_sku")),
              (V + "policy_disclosure_code_matches_policy_type", (CO,), trigger("policy_disclosure_item_sku"))]
JSON_CO = [("json_bodies_test.test_checkout_refusal_body_is_json", (CO,), refusal_json)]


def business(mutant):
    B = H.make_business()
    if mutant:
        mutants.apply(B, mutant)
    return B


def run_group(tests, mutant):
    out = {}
    for name, caps, fn in tests:
        t = T(business(mutant))
        try:
            for c in caps:
                t.requires_capability(c)
            fn(t)
            out[name] = {"outcome": "PASS"}
        except Skip as e:
            out[name] = {"outcome": "SKIP", "why": str(e)[:300]}
        except AssertionError as e:
            out[name] = {"outcome": "FAIL", "why": str(e)[:400]}
        except Exception as e:
            tb = traceback.extract_tb(e.__traceback__)[-1]
            out[name] = {"outcome": "FAIL", "why": f"{type(e).__name__}: {e!s}"[:300] + f" ({tb.name})"}
    return out


def run(mutant=None):
    cart = C.run(lambda: business(mutant))
    cart.update(run_group(JSON_CO, mutant))
    return {"checkout": run_group(CHECKOUT, mutant), "validation": run_group(VALIDATION, mutant), "cart_and_json": cart}


def counts(g):
    return {k: sum(r["outcome"] == k for r in g.values()) for k in ("PASS", "FAIL", "SKIP")}


if __name__ == "__main__":
    res = run(H.opts.get("--mutant"))
    doc = {"agent_profile_url": H.AGENT_URL, "pr212_variant": H.PR212, "mutant": H.opts.get("--mutant"),
           "counts": {g: counts(r) for g, r in res.items()}, "tests": res}
    doc["probe_not_in_suite"] = run_group([("update_inventory_with_buyer", (CO,), update_inventory_with_buyer)],
                                          H.opts.get("--mutant"))
    print(json.dumps(doc["counts"]), "probe", json.dumps(doc["probe_not_in_suite"]))
    if H.opts.get("--all_mutants") == "1":
        # Caught = a test that passed for the reader fails for the mutant.
        doc["mutants"] = {}
        for name in sorted(mutants.RULES):
            mr = run(name)
            doc["mutants"][name] = {g: sorted(k for k, r in mr[g].items() if r["outcome"] == "FAIL"
                                             and res[g][k]["outcome"] != "FAIL") for g in mr}
        n = 0
        for name, by in doc["mutants"].items():
            hit = [f"{g}: {', '.join(v)}" for g, v in by.items() if v]
            n += bool(hit)
            print(("CAUGHT   " if hit else "survives ") + name + (" by " + " | ".join(hit) if hit else ""))
        print(f"{n} of {len(doc['mutants'])} caught")
    json.dump(doc, open(H.out_path, "w"), indent=1, sort_keys=True)
