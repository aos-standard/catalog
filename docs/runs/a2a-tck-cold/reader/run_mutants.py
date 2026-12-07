#!/usr/bin/env python3
"""Public copy (2026-12-07): the probe branch for the five held ListTasks mutants is removed. Otherwise unchanged.

Run the transcribed TCK checks (tck_checks.py, fixed transport mode) on the frozen SUT and on each one-rule
mutant, and report which checks catch each mutant. Before scoring, a probe of our own confirms that each mutant
really breaks its rule (a mutant whose probe does not fire is reported as DEAD and not scored).

Usage: python3 -I -B run_mutants.py [--json ../runs/mutants_partA.json]
"""
import base64
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mutants as MU          # noqa: E402
import tck_checks as TC       # noqa: E402

URL = "http://sut.example/a2a"


def rpc(sut, method, params):
    st, h, body = sut.handle("POST", URL, {"A2A-Version": "1.0", "Content-Type": "application/json"},
                             json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode())
    return json.loads(body)


def send(sut, mid, **kw):
    m = {"role": "ROLE_USER", "parts": [{"text": "probe"}], "messageId": mid}
    m.update(kw.pop("msg", {}))
    return rpc(sut, "SendMessage", dict({"message": m}, **kw))


def _task(r):
    return (r.get("result") or {}).get("task") or {}


def probe(name, sut):
    """True if the mutant's rule is broken in a direct exchange (our own probe, not a TCK check)."""
    if name == "send_empty_result":
        return rpc(sut, "SendMessage", {"message": {"role": "ROLE_USER", "parts": [{"text": "x"}],
                                                    "messageId": "tck-complete-task-p"}}).get("result") == {}
    if name == "send_task_and_message":
        r = send(sut, "tck-complete-task-p")["result"]
        return "task" in r and "message" in r
    if name == "task_without_id":
        return "id" not in _task(send(sut, "tck-complete-task-p"))
    if name == "blocking_returns_working":
        return _task(send(sut, "tck-complete-task-p"))["status"]["state"] == "TASK_STATE_WORKING"
    if name == "nonblocking_waits":
        t = _task(send(sut, "tck-complete-task-p", configuration={"returnImmediately": True}))
        return t["status"]["state"] == "TASK_STATE_COMPLETED"
    if name == "context_id_replaced":
        return _task(send(sut, "tck-complete-task-p", msg={"contextId": "client-ctx"}))["contextId"] != "client-ctx"
    if name == "state_lowercase":
        return _task(send(sut, "tck-complete-task-p"))["status"]["state"] == "completed"
    if name == "snake_case_context_id":
        return "context_id" in _task(send(sut, "tck-complete-task-p"))
    if name == "followup_context_changed":
        t = _task(send(sut, "tck-input-required-p"))
        t2 = _task(send(sut, "tck-complete-task-p2", msg={"taskId": t["id"]}))
        return t2["contextId"] != t["contextId"]
    if name == "terminal_send_wrong_code":
        t = _task(send(sut, "tck-complete-task-p"))
        return send(sut, "x-p2", msg={"taskId": t["id"]})["error"]["code"] == -32602
    if name == "cancel_keeps_state":
        t = _task(send(sut, "tck-input-required-p"))
        return rpc(sut, "CancelTask", {"id": t["id"]})["result"]["status"]["state"] != "TASK_STATE_CANCELED"
    if name == "ctl_get_ignores_history_length":
        t = _task(send(sut, "tck-input-required-p"))
        send(sut, "tck-complete-task-p2", msg={"taskId": t["id"]})
        return len(rpc(sut, "GetTask", {"id": t["id"], "historyLength": 1})["result"].get("history", [])) > 1
    if name == "errorinfo_wrong_reason":
        return rpc(sut, "GetTask", {"id": "nope"})["error"]["data"][0]["reason"] == "UNSUPPORTED_OPERATION"
    if name == "response_id_not_echoed":
        st, h, body = sut.handle("POST", URL, {"A2A-Version": "1.0", "Content-Type": "application/json"},
                                 json.dumps({"jsonrpc": "2.0", "id": 7, "method": "GetTask", "params": {"id": _task(send(sut, "tck-complete-task-p"))["id"]}}).encode())
        return json.loads(body)["id"] != 7
    if name == "ctl_version_ignored":
        st, h, body = sut.handle("POST", URL, {"A2A-Version": "99.0", "Content-Type": "application/json"},
                                 json.dumps({"jsonrpc": "2.0", "id": 1, "method": "GetTask", "params": {"id": "x"}}).encode())
        return json.loads(body)["error"]["code"] != -32009
    if name == "ctl_push_wrong_code":
        return rpc(sut, "CreateTaskPushNotificationConfig", {"taskId": "t", "url": "https://e"})["error"]["code"] == -32004
    if name == "task_without_status":
        return "status" not in _task(send(sut, "x-p"))
    if name == "agent_message_without_role_parts":
        m = _task(send(sut, "x-p"))["status"]["message"]
        return "role" not in m and "parts" not in m
    if name == "agent_part_two_contents":
        p = _task(send(sut, "x-p"))["status"]["message"]["parts"][0]
        return "text" in p and "data" in p
    if name == "artifact_without_id":
        return "artifactId" not in _task(send(sut, "tck-artifact-text-p"))["artifacts"][0]
    if name == "ctl_timestamp_offset":
        return _task(send(sut, "x-p"))["status"]["timestamp"].endswith("+00:00")
    if name in ("card_skill_missing_fields", "card_interface_no_version", "ctl_card_no_description"):
        c = TC.fetch_card(sut)
        return {"card_skill_missing_fields": "name" not in c["skills"][0],
                "card_interface_no_version": "protocolVersion" not in c["supportedInterfaces"][0],
                "ctl_card_no_description": "description" not in c}[name]
    if name == "ctl_no_context_id":
        return "contextId" not in _task(send(sut, "tck-complete-task-p"))
    if name == "ctl_task_not_found_code":
        return rpc(sut, "GetTask", {"id": "nope"})["error"]["code"] == -32602
    if name == "ctl_accepts_any_media":
        r = rpc(sut, "SendMessage", {"message": {"role": "ROLE_USER", "messageId": "m-p",
                                                 "parts": [{"raw": base64.b64encode(b"x").decode(), "mediaType": "application/x-y"}]}})
        return "result" in r
    raise KeyError(name)


def probe_base(name):
    """The same probe on the frozen SUT must NOT fire (otherwise the probe is wrong)."""
    return probe(name, TC.load_sut(MU.SRC))


def main(argv):
    out_json = argv[argv.index("--json") + 1] if "--json" in argv else None
    base = {r[0]: r[2] for r in TC.run_all(MU.SRC, "fixed")}
    rows = []
    for name, rule, path_ctl, h, path in [(n, r, c, hh, p) for (n, r, c, hh, p) in MU.build()]:
        live = probe(name, TC.load_sut(path))
        base_fires = probe_base(name)
        res = {r[0]: r[2] for r in TC.run_all(path, "fixed")}
        caught = sorted(k for k in res if base.get(k) == "PASS" and res[k] in ("FAIL", "XFAIL", "ERROR"))
        skipped = sorted(k for k in res if base.get(k) == "PASS" and res[k] == "SKIP")
        rows.append({"mutant": name, "rule": rule, "control": path_ctl, "sha256_16": h,
                     "probe_fires": live, "probe_fires_on_frozen": base_fires, "caught_by": caught,
                     "pass_to_skip": skipped})
    print("baseline (frozen SUT, fixed mode): %s" % " ".join("%s=%d" % (k, list(base.values()).count(k))
                                                             for k in sorted(set(base.values()))))
    for r in rows:
        status = "DEAD" if not r["probe_fires"] or r["probe_fires_on_frozen"] else ("caught" if r["caught_by"] else "MISSED")
        print("%-30s %-3s %-6s %s" % (r["mutant"], "CTL" if r["control"] else "", status,
                                     (", ".join(c.replace("generic:", "") for c in r["caught_by"]) or "-") +
                                     ("   [PASS->SKIP: %s]" % ", ".join(r["pass_to_skip"]) if r["pass_to_skip"] else "")))
    if out_json:
        with open(out_json, "w") as f:
            json.dump({"baseline": base, "mutants": rows, "session": TC.SESSION}, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
