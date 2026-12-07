#!/usr/bin/env python3
"""Smoke checks of the frozen SUT, written with it (before any TCK check was read). usage: smoke.py SUT.py"""
import importlib.util, json, sys
s = importlib.util.spec_from_file_location("a", sys.argv[1]); a = importlib.util.module_from_spec(s); s.loader.exec_module(a)
H = {"Content-Type": "application/json", "A2A-Version": "1.0"}
n = [0]
def call(method, params=None, headers=H, raw=None):
    n[0] += 1
    body = raw if raw is not None else json.dumps({"jsonrpc": "2.0", "id": n[0], "method": method, **({"params": params} if params is not None else {})}).encode()
    st, h, b = a.handle("POST", "/a2a", headers, body)
    return st, json.loads(b) if b else None
def msg(mid, **kw):
    m = {"messageId": mid, "role": "ROLE_USER", "parts": [{"text": "hi"}]}; m.update(kw); return {"message": m}
ok = 0; bad = []
def check(name, cond):
    global ok
    if cond: ok += 1
    else: bad.append(name)
st, h, b = a.handle("GET", "/.well-known/agent-card.json", {}); card = json.loads(b)
check("card", st == 200 and card["supportedInterfaces"][0]["protocolBinding"] == "JSONRPC")
_, r = call("SendMessage", msg("tck-complete-task-1")); t = r["result"]["task"]
check("complete", t["status"]["state"] == "TASK_STATE_COMPLETED" and t["status"]["message"]["parts"][0]["text"] == "Hello from TCK")
check("ts", t["status"]["timestamp"].endswith("Z") and len(t["status"]["timestamp"]) == 24)
_, r = call("GetTask", {"id": t["id"], "historyLength": 0}); check("hist0", "history" not in r["result"])
_, r = call("GetTask", {"id": t["id"], "historyLength": 1}); check("hist1", len(r["result"]["history"]) == 1)
_, r = call("GetTask", {"id": t["id"]}); check("histall", len(r["result"]["history"]) == 2)
_, r = call("GetTask", {"id": "nope"}); check("notfound", r["error"]["code"] == -32001)
_, r = call("CancelTask", {"id": t["id"]}); check("notcancelable", r["error"]["code"] == -32002)
_, r = call("SendMessage", msg("x", taskId=t["id"])); check("terminal", r["error"]["code"] == -32004)
_, r = call("SendMessage", msg("tck-input-required-1")); t2 = r["result"]["task"]
check("input", t2["status"]["state"] == "TASK_STATE_INPUT_REQUIRED")
_, r = call("SendMessage", msg("y", taskId=t2["id"], contextId="other")); check("ctxmismatch", r["error"]["code"] == -32602)
_, r = call("SendMessage", msg("y", taskId=t2["id"])); check("continue", r["result"]["task"]["status"]["state"] == "TASK_STATE_COMPLETED" and r["result"]["task"]["contextId"] == t2["contextId"])
_, r = call("SendMessage", msg("tck-input-required-2")); t3 = r["result"]["task"]
_, r = call("CancelTask", {"id": t3["id"]}); check("cancel", r["result"]["status"]["state"] == "TASK_STATE_CANCELED")
_, r = call("SendMessage", msg("z", taskId="nope")); check("tasknotfound", r["error"]["code"] == -32001)
for p, chk in (("tck-artifact-text", lambda a_: a_["parts"][0]["text"] == "Generated text content"),
               ("tck-artifact-file-url", lambda a_: a_["parts"][0]["url"].startswith("https://")),
               ("tck-artifact-file", lambda a_: "raw" in a_["parts"][0] and a_["parts"][0]["filename"] == "output.txt"),
               ("tck-artifact-data", lambda a_: a_["parts"][0]["data"]["count"] == 42)):
    _, r = call("SendMessage", msg(p + "-1")); check(p, chk(r["result"]["task"]["artifacts"][0]))
_, r = call("SendMessage", msg("tck-message-response-1")); check("message", r["result"]["message"]["parts"][0]["text"] == "Direct message response")
_, r = call("SendMessage", msg("tck-reject-task-1")); check("reject", r["result"]["task"]["status"]["state"] == "TASK_STATE_REJECTED")
_, r = call("SendMessage", {"message": {"messageId": "m", "role": "ROLE_USER", "parts": [{"raw": "aGk=", "mediaType": "image/png"}]}}); check("ctype", r["error"]["code"] == -32005)
_, r = call("SendMessage", {"message": {"messageId": "m", "role": "ROLE_USER", "parts": []}}); check("noparts", r["error"]["code"] == -32602)
_, r = call("SendMessage", msg("tck-complete-task-2"), headers={"Content-Type": "application/json"}); check("noversion", r["error"]["code"] == -32009)
_, r = call("SendMessage", msg("tck-complete-task-3"), headers={"Content-Type": "application/json", "A2A-Version": "1.0.1"}); check("patch", "result" in r)
_, r = call("SendMessage", msg("tck-complete-task-4", ), headers={"Content-Type": "application/json", "A2A-Version": "2.0"}); check("v2", r["error"]["code"] == -32009)
_, r = call("SendMessage", dict(msg("tck-complete-task-5"), configuration={"returnImmediately": True})); t5 = r["result"]["task"]
check("immediate", t5["status"]["state"] == "TASK_STATE_WORKING")
_, r = call("GetTask", {"id": t5["id"]}); check("settled", r["result"]["status"]["state"] == "TASK_STATE_COMPLETED")
_, r = call("ListTasks", {}); L = r["result"]
check("list", L["nextPageToken"] == "" and L["totalSize"] == len(L["tasks"]) and all("artifacts" not in x for x in L["tasks"]))
ts = [x["status"]["timestamp"] for x in L["tasks"]]; check("order", ts == sorted(ts, reverse=True))
_, r = call("ListTasks", {"pageSize": 2}); check("page", len(r["result"]["tasks"]) == 2 and r["result"]["nextPageToken"])
_, r2 = call("ListTasks", {"pageSize": 2, "pageToken": r["result"]["nextPageToken"]}); check("page2", r2["result"]["tasks"][0]["id"] not in [x["id"] for x in r["result"]["tasks"]])
_, r = call("ListTasks", {"includeArtifacts": True}); check("ia", any("artifacts" in x for x in r["result"]["tasks"]))
_, r = call("ListTasks", {"pageSize": 150}); check("ps", r["error"]["code"] == -32602)
_, r = call("ListTasks", {"status": "TASK_STATE_RUNNING"}); check("st", r["error"]["code"] == -32602)
_, r = call("ListTasks", {"status": "TASK_STATE_CANCELED"}); check("stfilter", all(x["status"]["state"] == "TASK_STATE_CANCELED" for x in r["result"]["tasks"]) and r["result"]["tasks"])
_, r = call("ListTasks", {"contextId": t2["contextId"]}); check("ctxfilter", [x["id"] for x in r["result"]["tasks"]] == [t2["id"]])
_, r = call("Nope"); check("method", r["error"]["code"] == -32601)
_, r = call("x", raw=b"{bad"); check("parse", r["error"]["code"] == -32700)
_, r = call("x", raw=json.dumps({"jsonrpc": "1.0", "id": 1, "method": "GetTask"}).encode()); check("invreq", r["error"]["code"] == -32600)
_, r = call("SendStreamingMessage", msg("s")); check("stream", r["error"]["code"] == -32004)
_, r = call("CreateTaskPushNotificationConfig", {}); check("push", r["error"]["code"] == -32003)
_, r = call("GetExtendedAgentCard"); check("ext", r["error"]["code"] == -32004)
print(ok, "ok", bad)
sys.exit(1 if bad else 0)
