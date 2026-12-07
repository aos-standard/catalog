#!/usr/bin/env python3
"""A minimal A2A server (Agent Card + JSON-RPC binding, unary operations only), in-process, written from the A2A
specification v1.0.1 (a2aproject/A2A 3303592, docs/specification.md sections 3.1-3.4, 3.6, 4.1, 5.3-5.7, 8.1-8.3,
8.6, 9.1-9.5, and specification/a2a.proto) and the TCK's SUT behaviour (docs/SUT_REQUIREMENTS.md and
scenarios/core_operations.feature at a2a-tck 5e6f37c). No TCK check or test was read before freezing.

Not implemented on purpose: streaming, push notifications, the extended card, authentication, Agent Card signing.
The card says so (streaming, pushNotifications and extendedAgentCard are false), so those methods return the
capability errors of section 3.3.4.

handle(method, url, headers, body) -> (status, headers, body). Readings where the text leaves a choice are marked Rn.
"""
import base64
import json
import re
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlsplit

BASE = "http://sut.example"
RPC_PATH = "/a2a"
SUPPORTED_VERSIONS = {"1.0"}
INPUT_MODES = ["text/plain", "application/json"]
OUTPUT_MODES = ["text/plain", "application/json"]
TERMINAL = {"TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED", "TASK_STATE_REJECTED"}
INTERRUPTED = {"TASK_STATE_INPUT_REQUIRED", "TASK_STATE_AUTH_REQUIRED"}
STATES = ["TASK_STATE_SUBMITTED", "TASK_STATE_WORKING", "TASK_STATE_COMPLETED", "TASK_STATE_FAILED",
          "TASK_STATE_CANCELED", "TASK_STATE_INPUT_REQUIRED", "TASK_STATE_REJECTED", "TASK_STATE_AUTH_REQUIRED"]
ROLES = {"ROLE_USER", "ROLE_AGENT"}

CARD = {
    "name": "Cold-run SUT",
    "description": "A minimal A2A agent written from the specification text.",
    "supportedInterfaces": [{"url": BASE + RPC_PATH, "protocolBinding": "JSONRPC", "protocolVersion": "1.0"}],
    "version": "1.0.0",
    "capabilities": {"streaming": False, "pushNotifications": False, "extendedAgentCard": False},
    "defaultInputModes": INPUT_MODES,
    "defaultOutputModes": OUTPUT_MODES,
    "skills": [{"id": "echo", "name": "Echo", "description": "Completes each task.", "tags": ["test"]}],
}

ERR = {  # section 5.4 and 9.5
    "parse": (-32700, "Invalid JSON payload"), "invalid_request": (-32600, "Request payload validation error"),
    "method": (-32601, "Method not found"), "params": (-32602, "Invalid parameters"),
    "internal": (-32603, "Internal error"),
    "TaskNotFoundError": (-32001, "Task not found"), "TaskNotCancelableError": (-32002, "Task cannot be canceled"),
    "PushNotificationNotSupportedError": (-32003, "Push notifications are not supported"),
    "UnsupportedOperationError": (-32004, "This operation is not supported"),
    "ContentTypeNotSupportedError": (-32005, "Incompatible content types"),
    "VersionNotSupportedError": (-32009, "Protocol version is not supported"),
}
REASON = {"TaskNotFoundError": "TASK_NOT_FOUND", "TaskNotCancelableError": "TASK_NOT_CANCELABLE",
          "PushNotificationNotSupportedError": "PUSH_NOTIFICATION_NOT_SUPPORTED",
          "UnsupportedOperationError": "UNSUPPORTED_OPERATION", "ContentTypeNotSupportedError": "CONTENT_TYPE_NOT_SUPPORTED",
          "VersionNotSupportedError": "VERSION_NOT_SUPPORTED"}


class A2AError(Exception):
    def __init__(self, kind, detail=None, field=None):
        super().__init__(kind)
        self.kind, self.detail, self.field = kind, detail, field

    def obj(self):
        code, msg = ERR[self.kind]
        e = {"code": code, "message": msg}
        if self.kind in REASON:
            e["data"] = [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": REASON[self.kind],
                          "domain": "a2a-protocol.org", "metadata": self.detail or {}}]
        elif self.kind == "params" and self.field:
            e["data"] = [{"@type": "type.googleapis.com/google.rpc.BadRequest",
                          "fieldViolations": [{"field": self.field, "description": self.detail or "invalid"}]}]
        return e


def now_ts():
    t = time.time()
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % int((t % 1) * 1000)


TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?Z$")


def parse_ts(v):
    if not isinstance(v, str) or not TS_RE.match(v):
        raise A2AError("params", "must be an ISO 8601 UTC timestamp", "statusTimestampAfter")
    return v.replace("Z", "")[:23].ljust(23, "0") if "." in v else v.replace("Z", "") + ".000"


class Store:
    def __init__(self):
        self.tasks = {}      # id -> task dict (wire form, history kept in full)
        self.seq = 0         # R1: ties in status time are broken by creation order, newest first


STORE = Store()


def _int(params, key, lo=None, hi=None):
    if key not in params:
        return None
    v = params[key]
    if isinstance(v, bool) or not isinstance(v, int):
        raise A2AError("params", "must be an integer", key)
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        raise A2AError("params", "out of range", key)
    return v


def _view(task, history_length=None, include_artifacts=True):
    t = {k: v for k, v in task.items() if not k.startswith("_")}
    hist = t.pop("history", [])
    if history_length is None:
        if hist:
            t["history"] = list(hist)
    elif history_length > 0 and hist:
        t["history"] = hist[-history_length:]
    if not include_artifacts:
        t.pop("artifacts", None)
    elif not t.get("artifacts"):
        t.pop("artifacts", None)    # R2: ProtoJSON omits an empty repeated field
    return t


def _agent_msg(task, text):
    return {"messageId": str(uuid.uuid4()), "contextId": task["contextId"], "taskId": task["id"], "role": "ROLE_AGENT",
            "parts": [{"text": text}]}


def _set_state(task, state, text=None):
    task["status"] = {"state": state, "timestamp": now_ts()}
    if text is not None:
        m = _agent_msg(task, text)
        task["status"]["message"] = m
        task["history"].append(m)
    STORE.seq += 1
    task["_order"] = STORE.seq


def _validate_message(m):
    if not isinstance(m, dict):
        raise A2AError("params", "message is required", "message")
    if not isinstance(m.get("messageId"), str) or not m["messageId"]:
        raise A2AError("params", "messageId is required", "message.messageId")
    if m.get("role") not in ROLES:
        raise A2AError("params", "role must be ROLE_USER or ROLE_AGENT", "message.role")
    parts = m.get("parts")
    if not isinstance(parts, list) or not parts:
        raise A2AError("params", "At least one part is required", "message.parts")
    for i, p in enumerate(parts):
        if not isinstance(p, dict):
            raise A2AError("params", "part must be an object", "message.parts[%d]" % i)
        content = [k for k in ("text", "raw", "url", "data") if k in p]
        if len(content) != 1:
            raise A2AError("params", "exactly one of text, raw, url, data", "message.parts[%d]" % i)
        k = content[0]
        if k in ("text", "url") and not isinstance(p[k], str):
            raise A2AError("params", k + " must be a string", "message.parts[%d].%s" % (i, k))
        if k == "raw":
            try:
                base64.b64decode(p["raw"], validate=True)
            except Exception:
                raise A2AError("params", "raw must be base64", "message.parts[%d].raw" % i)
        mt = p.get("mediaType")
        if mt is None and k == "data":
            mt = "application/json"                      # R3: a data part is taken as application/json
        if mt is not None and mt.split(";")[0].strip().lower() not in INPUT_MODES:
            raise A2AError("ContentTypeNotSupportedError", {"mediaType": str(mt)})
    for k in ("contextId", "taskId"):
        if k in m and not isinstance(m[k], str):
            raise A2AError("params", k + " must be a string", "message." + k)


PREFIXES = [  # scenarios/core_operations.feature; the longest prefix wins (tck-artifact-file-url before tck-artifact-file)
    "tck-artifact-file-url", "tck-artifact-file", "tck-artifact-text", "tck-artifact-data", "tck-message-response",
    "tck-input-required", "tck-reject-task", "tck-complete-task"]


def _execute(task, message):
    """Runs the executor on a task in SUBMITTED or INPUT_REQUIRED state. Returns a direct Message or None."""
    mid = message["messageId"]
    pre = next((p for p in PREFIXES if mid.startswith(p)), None)

    def artifact(part, name=None):
        a = {"artifactId": str(uuid.uuid4()), "parts": [part]}
        if name:
            a["name"] = name
        task.setdefault("artifacts", []).append(a)
    if pre == "tck-artifact-text":
        artifact({"text": "Generated text content"})
    elif pre == "tck-artifact-file":
        artifact({"raw": base64.b64encode(b"file content").decode(), "filename": "output.txt", "mediaType": "text/plain"})
    elif pre == "tck-artifact-file-url":
        artifact({"url": "https://example.com/output.txt", "filename": "output.txt", "mediaType": "text/plain"})
    elif pre == "tck-artifact-data":
        artifact({"data": {"key": "value", "count": 42}, "mediaType": "application/json"})
    if pre == "tck-input-required" and task["status"]["state"] != "TASK_STATE_INPUT_REQUIRED":
        _set_state(task, "TASK_STATE_INPUT_REQUIRED", "Please provide more input")
    elif pre == "tck-reject-task":
        _set_state(task, "TASK_STATE_REJECTED", "rejected")
    elif pre == "tck-complete-task":
        _set_state(task, "TASK_STATE_COMPLETED", "Hello from TCK")
    else:
        _set_state(task, "TASK_STATE_COMPLETED", "Done")


def send_message(params):
    m = params.get("message")
    _validate_message(m)
    cfg = params.get("configuration") or {}
    if not isinstance(cfg, dict):
        raise A2AError("params", "configuration must be an object", "configuration")
    hl = _int(cfg, "historyLength", lo=0)
    ri = cfg.get("returnImmediately", False)
    if not isinstance(ri, bool):
        raise A2AError("params", "returnImmediately must be a boolean", "configuration.returnImmediately")
    tid, cid = m.get("taskId"), m.get("contextId")
    if tid:
        task = STORE.tasks.get(tid)
        if task is None:
            raise A2AError("TaskNotFoundError", {"taskId": tid})
        if task["status"]["state"] in TERMINAL:
            raise A2AError("UnsupportedOperationError", {"taskId": tid, "state": task["status"]["state"]})
        if cid and cid != task["contextId"]:
            raise A2AError("params", "contextId does not match the task", "message.contextId")   # R4: no A2A code named
        m = dict(m, contextId=task["contextId"])
    else:
        if m["messageId"].startswith("tck-message-response"):
            reply = {"messageId": str(uuid.uuid4()), "role": "ROLE_AGENT", "parts": [{"text": "Direct message response"}],
                     "contextId": cid or str(uuid.uuid4())}
            return {"message": reply}
        task = {"id": str(uuid.uuid4()), "contextId": cid or str(uuid.uuid4()), "history": []}
        m = dict(m, contextId=task["contextId"])
        _set_state(task, "TASK_STATE_SUBMITTED")
        STORE.tasks[task["id"]] = task
    m = dict(m, taskId=task["id"])
    task["history"].append(m)
    if ri:
        _set_state(task, "TASK_STATE_WORKING")
        task["_pending"] = m                 # R5: work continues after the response; it finishes before the next call
        return {"task": _view(task, hl)}
    _execute(task, m)
    return {"task": _view(task, hl)}


def _settle():
    for t in STORE.tasks.values():
        m = t.pop("_pending", None)
        if m is not None and t["status"]["state"] == "TASK_STATE_WORKING":
            _execute(t, m)


def _task_id(params):
    tid = params.get("id")
    if not isinstance(tid, str) or not tid:
        raise A2AError("params", "id is required", "id")
    task = STORE.tasks.get(tid)
    if task is None:
        raise A2AError("TaskNotFoundError", {"taskId": tid})
    return task


def get_task(params):
    hl = _int(params, "historyLength", lo=0)
    return _view(_task_id(params), hl)


def list_tasks(params):
    ps = _int(params, "pageSize", lo=1, hi=100)
    ps = 50 if ps is None else ps
    hl = _int(params, "historyLength", lo=0)
    ia = params.get("includeArtifacts", False)
    if not isinstance(ia, bool):
        raise A2AError("params", "includeArtifacts must be a boolean", "includeArtifacts")
    st = params.get("status")
    if st is not None and st not in STATES:
        raise A2AError("params", "invalid status value", "status")
    cid = params.get("contextId")
    if cid is not None and not isinstance(cid, str):
        raise A2AError("params", "contextId must be a string", "contextId")
    after = parse_ts(params["statusTimestampAfter"]) if "statusTimestampAfter" in params else None
    rows = [t for t in STORE.tasks.values()
            if (not cid or t["contextId"] == cid) and (not st or t["status"]["state"] == st)
            and (after is None or parse_ts(t["status"]["timestamp"]) >= after)]
    rows.sort(key=lambda t: (t["status"]["timestamp"], t["_order"]), reverse=True)
    start = 0
    tok = params.get("pageToken", "")
    if tok:
        try:
            start = int(base64.urlsafe_b64decode(tok.encode()).decode())
            assert 0 < start <= len(rows)
        except Exception:
            raise A2AError("params", "invalid page token", "pageToken")
    page = rows[start:start + ps]
    nxt = start + ps
    return {"tasks": [_view(t, hl, ia) for t in page],
            "nextPageToken": base64.urlsafe_b64encode(str(nxt).encode()).decode() if nxt < len(rows) else "",
            "pageSize": ps, "totalSize": len(rows)}


def cancel_task(params):
    task = _task_id(params)
    if task["status"]["state"] in TERMINAL:
        raise A2AError("TaskNotCancelableError", {"taskId": task["id"], "state": task["status"]["state"]})
    task.pop("_pending", None)
    _set_state(task, "TASK_STATE_CANCELED")
    return _view(task)


def _unsupported(kind):
    def f(params):
        raise A2AError(kind)
    return f


METHODS = {
    "SendMessage": send_message, "GetTask": get_task, "ListTasks": list_tasks, "CancelTask": cancel_task,
    "SendStreamingMessage": _unsupported("UnsupportedOperationError"),
    "SubscribeToTask": _unsupported("UnsupportedOperationError"),
    "GetExtendedAgentCard": _unsupported("UnsupportedOperationError"),
    "CreateTaskPushNotificationConfig": _unsupported("PushNotificationNotSupportedError"),
    "GetTaskPushNotificationConfig": _unsupported("PushNotificationNotSupportedError"),
    "ListTaskPushNotificationConfigs": _unsupported("PushNotificationNotSupportedError"),
    "DeleteTaskPushNotificationConfig": _unsupported("PushNotificationNotSupportedError"),
}


def _json(status, obj, extra=None):
    h = {"Content-Type": "application/json"}
    h.update(extra or {})
    return status, h, json.dumps(obj).encode()


def _version(headers, query):
    v = next((val for k, val in headers.items() if k.lower() == "a2a-version"), None)
    if v is None:
        v = dict(parse_qsl(query)).get("A2A-Version")
    v = (v or "").strip() or "0.3"                # 3.6.2: an empty value is 0.3
    mm = ".".join(v.split(".")[:2])               # 3.6: the patch number is not considered
    return mm if mm in SUPPORTED_VERSIONS else None


def rpc(headers, query, body):
    try:
        req = json.loads(body.decode("utf-8"))
    except Exception:
        return {"jsonrpc": "2.0", "id": None, "error": A2AError("parse").obj()}
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str) or \
            ("id" in req and not (req["id"] is None or isinstance(req["id"], (str, int))) or isinstance(req.get("id"), bool)):
        rid = req.get("id") if isinstance(req, dict) and isinstance(req.get("id"), (str, int)) else None
        return {"jsonrpc": "2.0", "id": rid, "error": A2AError("invalid_request").obj()}
    rid = req.get("id")
    try:
        f = METHODS.get(req["method"])
        if f is None:
            raise A2AError("method")
        if _version(headers, query) is None:
            raise A2AError("VersionNotSupportedError", {"supportedVersions": sorted(SUPPORTED_VERSIONS)})
        params = req.get("params", {})
        if not isinstance(params, dict):
            raise A2AError("params", "params must be an object", "params")
        _settle()
        result = f(params)
        return {"jsonrpc": "2.0", "id": rid, "result": result}
    except A2AError as e:
        return {"jsonrpc": "2.0", "id": rid, "error": e.obj()}


def handle(method, url, headers, body=b""):
    u = urlsplit(url)
    if u.path == "/.well-known/agent-card.json":
        if method != "GET":
            return 405, {"Allow": "GET"}, b""
        raw = json.dumps(CARD).encode()
        return 200, {"Content-Type": "application/json", "Cache-Control": "max-age=300",
                     "ETag": '"%s"' % CARD["version"]}, raw
    if u.path == RPC_PATH:
        if method != "POST":
            return 405, {"Allow": "POST"}, b""
        ct = next((v for k, v in headers.items() if k.lower() == "content-type"), "")
        if ct.split(";")[0].strip().lower() != "application/json":
            return 415, {"Content-Type": "text/plain"}, b"application/json required"     # R6
        return _json(200, rpc(headers, u.query, body))                                 # R7: JSON-RPC errors use HTTP 200
    return 404, {}, b""
