#!/usr/bin/env python3
"""Python transcription of the a2a-tck 5e6f37c checks that apply to a JSON-RPC-only agent, run in-process
against a frozen SUT (reader/a2a_sut_v1.py) or a mutant of it. The TCK's own code is not run.

Transcribed so far (part A):
  - tck/transport/jsonrpc_client.py   (request shape, success flag, error code)
  - tck/transport/dispatch.py         (sample_input -> call, "-jsonrpc" suffix on messageId/taskId)
  - tests/compatibility/core_operations/test_requirements.py (generic MUST/SHOULD/MAY runner, capability skip)
  - tck/validators/error_binding.py   (jsonrpc branch), jsonrpc/response_validator.py, json_schema.py
  - tck/validators/payload.py + jsonrpc/payload.py + _json.py (validate_message_response_contains_field)
  - tck/requirements/core_operations.py (the RequirementSpec fields the generic runner reads)

Two transport modes:
  asis  - as the TCK sends: POST to <interface url> + "/" (httpx base_url join) and snake_case keys for
          history_length, context_id, page_size, page_token, include_artifacts, status_timestamp_after.
  fixed - the same checks, with the request sent to the interface url and camelCase keys (spec 5.5).
The fixed mode separates the check logic from the known transport issues (a2a-tck #242, #263, #264).

Usage: python3 -I -B tck_checks.py [path/to/sut.py] [--mode asis|fixed|both] [--json out.json]
"""
import importlib.util
import json
import os
import sys
import uuid
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(HERE, "..", "src", "specification", "a2a.json")
# jsonschema is the only third-party library used (the TCK uses it for the same purpose). It lives in the
# user site, which -I hides, so add that one directory explicitly.
_USER_SITE = os.path.expanduser("~/.local/lib/python%d.%d/site-packages" % sys.version_info[:2])
if os.path.isdir(_USER_SITE) and _USER_SITE not in sys.path:
    sys.path.append(_USER_SITE)
from jsonschema.validators import validator_for  # noqa: E402

SESSION = uuid.uuid4().hex[:8]


def tck_id(name):                     # requirements/base.py
    return "tck-%s-%s" % (name, SESSION)


# --- error bindings (requirements/base.py, jsonrpc codes only) ---
ERR = {"TaskNotFoundError": -32001, "TaskNotCancelableError": -32002, "PushNotificationNotSupportedError": -32003,
       "UnsupportedOperationError": -32004, "ContentTypeNotSupportedError": -32005,
       "ExtendedAgentCardNotConfiguredError": -32007, "ExtensionSupportRequiredError": -32008,
       "VersionNotSupportedError": -32009, "InvalidRequestError": -32600, "MethodNotFoundError": -32601,
       "InvalidParamsError": -32602, "InternalError": -32603, "ParseError": -32700}


class Crash(Exception):
    """The TCK test would end in an uncaught exception (pytest ERROR), e.g. response.json() on an empty body."""


# --- transport (jsonrpc_client.py) ---
class Resp:
    def __init__(self, success, raw, status=None, headers=None):
        self.success, self.raw_response, self.status_code, self.headers = success, raw, status, headers or {}

    @property
    def error(self):
        if isinstance(self.raw_response, dict) and "error" in self.raw_response:
            e = self.raw_response["error"]
            return e.get("message", str(e)) if isinstance(e, dict) else str(e)
        return None

    @property
    def error_code(self):
        if isinstance(self.raw_response, dict) and "error" in self.raw_response:
            e = self.raw_response["error"]
            return e.get("code") if isinstance(e, dict) else None
        return None

    def _task_field(self, f):
        r = self.raw_response.get("result", {}) if isinstance(self.raw_response, dict) else None
        if not isinstance(r, dict):
            return None
        t = r.get("task", r)
        return t.get(f) if isinstance(t, dict) else None

    @property
    def task_id(self):
        return self._task_field("id")

    @property
    def context_id(self):
        return self._task_field("contextId")


SNAKE_TO_CAMEL = {"history_length": "historyLength", "context_id": "contextId", "page_size": "pageSize",
                  "page_token": "pageToken", "include_artifacts": "includeArtifacts",
                  "status_timestamp_after": "statusTimestampAfter", "task_id": "taskId"}


class Client:
    transport = "jsonrpc"

    def __init__(self, sut, url, mode):
        self.sut, self.mode, self._id = sut, mode, 0
        self.url = url.rstrip("/") + "/" if mode == "asis" else url     # httpx: base_url + "/" -> "<url>/"

    def _params(self, p):
        if self.mode == "asis":
            return p
        return {SNAKE_TO_CAMEL.get(k, k): v for k, v in p.items()}

    def call(self, method, params, headers=None):
        self._id += 1
        payload = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": self._params(params)}
        h = {"A2A-Version": "1.0", "Content-Type": "application/json"}
        h.update(headers or {})
        st, rh, body = self.sut.handle("POST", self.url, h, json.dumps(payload).encode())
        try:
            data = json.loads(body.decode("utf-8"))
        except Exception:
            raise Crash("HTTP %s, body not JSON (%r)" % (st, body[:60]))
        return Resp("error" not in data, data, st, rh)

    @staticmethod
    def _build(**kw):
        return {k: v for k, v in kw.items() if v is not None}

    def send_message(self, message, configuration=None, metadata=None):
        return self.call("SendMessage", self._build(message=message, configuration=configuration, metadata=metadata))

    def get_task(self, id, history_length=None):
        return self.call("GetTask", self._build(id=id, history_length=history_length))

    def list_tasks(self, context_id, status=None, page_size=None, page_token=None, history_length=None,
                   status_timestamp_after=None, include_artifacts=None):
        p = self._build(status=status, page_size=page_size, page_token=page_token, history_length=history_length,
                        status_timestamp_after=status_timestamp_after, include_artifacts=include_artifacts)
        p["context_id"] = context_id
        return self.call("ListTasks", p)

    def cancel_task(self, id):
        return self.call("CancelTask", {"id": id})


# --- dispatch.py ---
DESCRIPTORS = {
    "SendMessage": ("send_message", ["message"], ["configuration", "metadata"]),
    "GetTask": ("get_task", ["id"], ["history_length"]),
    "ListTasks": ("list_tasks", ["context_id"], ["status", "page_size", "page_token", "history_length",
                                                 "status_timestamp_after", "include_artifacts"]),
    "CancelTask": ("cancel_task", ["id"], []),
}


class Skip(Exception):
    pass


def execute_operation(client, req):
    if req["operation"] is None:
        raise Skip("no operation")
    method, required, optional = DESCRIPTORS[req["operation"]]
    sample = json.loads(json.dumps(req.get("sample_input") or {}))
    msg = sample.get("message")
    if isinstance(msg, dict):
        for k in ("messageId", "taskId"):
            if k in msg:
                msg[k] = "%s-%s" % (msg[k], client.transport)
    missing = [k for k in required if k not in sample]
    if missing:
        raise Skip("sample_input missing %s" % missing)
    args = [sample[k] for k in required]
    kwargs = {k: sample[k] for k in optional if k in sample}
    return getattr(client, method)(*args, **kwargs)


# --- json_schema.py + jsonrpc/response_validator.py ---
class SchemaValidator:
    def __init__(self, path):
        with open(path) as f:
            self._schema = json.load(f)
        self._ref = {}
        for d in self._schema.get("definitions", {}):
            c = d.replace(" ", "")
            self._ref["lf.a2a.v1.%s.jsonschema.json" % c] = d
            self._ref["a2a.v1.%s.jsonschema.json" % c] = d
            if d in ("Struct", "Timestamp", "Value"):
                self._ref["google.protobuf.%s.jsonschema.json" % d] = d

    def _resolve_ref(self, ref, visited):
        name = ref[len("#/definitions/"):] if ref.startswith("#/definitions/") else self._ref.get(ref)
        if name is None:
            return None
        if name in visited:
            return {"type": "object"}
        d = self._schema.get("definitions", {}).get(name)
        return self._resolve(d, visited | {name}) if d else None

    def _resolve(self, obj, visited=None):
        visited = visited or set()
        if isinstance(obj, dict):
            if "$ref" in obj:
                r = self._resolve_ref(obj["$ref"], visited)
                if r is not None:
                    if len(obj) > 1:
                        out = dict(r)
                        for k, v in obj.items():
                            if k != "$ref":
                                out[k] = self._resolve(v, visited)
                        return out
                    return r
                if len(obj) == 1:
                    return {"type": "object", "additionalProperties": True}
                return {k: self._resolve(v, visited) for k, v in obj.items() if k != "$ref"}
            return {k: self._resolve(v, visited) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._resolve(i, visited) for i in obj]
        return obj

    def _definition(self, ref):
        defs = self._schema.get("definitions", {})
        for p in ("#/definitions/", "#/$defs/"):
            if ref.startswith(p):
                return defs.get(ref[len(p):])
        if ref in defs:
            return defs[ref]
        for d in defs:
            if d.replace(" ", "") == ref.replace(" ", ""):
                return defs[d]
        return None

    def validate(self, obj, ref):
        d = self._definition(ref)
        if d is None:
            return ["Unknown schema reference: %s" % ref]
        r = self._resolve(d)
        v = validator_for(r)(r)
        return ["%s: %s" % (list(e.absolute_path), e.message) for e in v.iter_errors(obj)]

    def validate_jsonrpc(self, resp, ref):
        errs = []
        if not isinstance(resp, dict):
            return ["Response is not a JSON object"]
        if resp.get("jsonrpc") != "2.0":
            errs.append("$.jsonrpc: expected '2.0'")
        if "id" not in resp:
            errs.append("$.id: missing")
        if "error" in resp:
            return errs + ["$.error: JSON-RPC error response"]
        if "result" not in resp:
            return errs + ["$.result: missing"]
        if errs:
            return errs
        return self.validate(resp["result"], ref)


# --- payload validators ---
def contains_field(field):
    def _v(resp, transport):
        data = resp.raw_response
        result = data.get("result", data) if isinstance(data, dict) else {}
        result = result if isinstance(result, dict) else {}
        inner = result.get("task") or result.get("message") or result
        return [] if inner.get(field) is not None else ["Response result must include '%s'" % field]
    return _v


# --- core_operations.py: the fields the generic runner reads ---
def M(text, mid, **extra):
    m = {"role": "ROLE_USER", "parts": [{"text": text}], "messageId": tck_id(mid)}
    m.update(extra)
    return m


def CORE_REQUIREMENTS():
    R = []

    def add(id, level, op, tags, sample=None, err=None, schema=None, validators=()):
        R.append({"id": id, "level": level, "operation": op, "tags": tags, "sample_input": sample,
                  "expected_error": err, "schema": schema, "validators": list(validators)})
    add("CORE-SEND-001", "MUST", "SendMessage", ["core", "send-message"],
        {"message": M("Hello from TCK", "complete-task")}, schema="SendMessageResponse")
    add("CORE-SEND-002", "MUST", "SendMessage", ["core", "send-message", "error", "multi-operation"],
        err="UnsupportedOperationError")
    add("CORE-SEND-003", "MUST", "SendMessage", ["core", "send-message", "error"],
        {"message": {"role": "ROLE_USER", "parts": [{"raw": "dGNr", "mediaType": "application/x-unsupported-tck-type"}],
                     "messageId": tck_id("send-003")}}, err="ContentTypeNotSupportedError")
    for sid, txt in (("CORE-STREAM-001", "stream-001"), ("CORE-STREAM-002", "stream-002"), ("CORE-STREAM-003", "stream-003")):
        add(sid, "MUST", "SendStreamingMessage", ["core", "streaming"], {"message": M("Stream", txt)})
    add("CORE-GET-001", "MUST", "GetTask", ["core", "get-task", "multi-operation"], schema="Task")
    add("CORE-GET-002", "MUST", "GetTask", ["core", "get-task", "error"], {"id": tck_id("nonexistent-get-002")},
        err="TaskNotFoundError")
    add("CORE-LIST-001", "MUST", "ListTasks", ["core", "list-tasks", "authorization"],
        {"context_id": tck_id("test-context")}, schema="ListTasksResponse")
    add("CORE-LIST-002", "MUST", "ListTasks", ["core", "list-tasks", "pagination"],
        {"context_id": tck_id("test-context"), "page_size": 2}, schema="ListTasksResponse")
    add("CORE-LIST-003", "MUST", "ListTasks", ["core", "list-tasks"],
        {"context_id": tck_id("test-context")}, schema="ListTasksResponse")
    add("CORE-LIST-004", "MUST", "ListTasks", ["core", "list-tasks", "pagination"],
        {"context_id": tck_id("test-context"), "page_size": 100}, schema="ListTasksResponse")
    add("CORE-LIST-005", "MUST", "ListTasks", ["core", "list-tasks"],
        {"context_id": tck_id("test-context"), "include_artifacts": False}, schema="ListTasksResponse")
    add("CORE-CANCEL-001", "MUST", "CancelTask", ["core", "cancel-task", "multi-operation"], schema="Task")
    add("CORE-CANCEL-002", "MUST", "CancelTask", ["core", "cancel-task", "error", "multi-operation"],
        err="TaskNotCancelableError")
    add("CORE-CANCEL-003", "MUST", "CancelTask", ["core", "cancel-task", "error"],
        {"id": tck_id("nonexistent-cancel-003")}, err="TaskNotFoundError")
    add("CORE-EXECUTION-MODE-001", "MUST", "SendMessage", ["core", "execution-mode"],
        {"message": M("Blocking request", "complete-task"), "configuration": {"returnImmediately": False}},
        schema="SendMessageResponse")
    add("CORE-EXECUTION-MODE-002", "MUST", "SendMessage", ["core", "execution-mode"],
        {"message": M("Non-blocking request", "complete-task"), "configuration": {"returnImmediately": True}},
        schema="SendMessageResponse")
    add("CORE-MULTI-001", "MAY", "SendMessage", ["core", "multi-turn", "context"],
        {"message": M("Message without contextId", "complete-task")}, schema="SendMessageResponse")
    add("CORE-MULTI-001a", "MUST", "SendMessage", ["core", "multi-turn", "context"],
        {"message": M("Message without contextId", "complete-task")}, schema="SendMessageResponse",
        validators=[contains_field("contextId")])
    add("CORE-MULTI-002", "MAY", "SendMessage", ["core", "multi-turn", "context"],
        {"message": M("Message with contextId", "complete-task", contextId=tck_id("client-context-001"))},
        schema="SendMessageResponse")
    add("CORE-MULTI-002a", "MUST", "SendMessage", ["core", "multi-turn", "context", "error"],
        {"message": M("Message with client contextId", "complete-task", contextId=tck_id("client-context-rejected"))},
        schema="SendMessageResponse")
    add("CORE-MULTI-003", "MUST", "SendMessage", ["core", "multi-turn", "task-id"],
        {"message": M("New task request", "complete-task")}, schema="SendMessageResponse")
    add("CORE-MULTI-004", "MUST", "SendMessage", ["core", "multi-turn", "task-id", "error"],
        {"message": M("Message to invalid task", "multi-004", taskId=tck_id("nonexistent-multi-004"))},
        err="TaskNotFoundError")
    for i in range(1, 7):
        add("CORE-HIST-00%d" % i, "SHOULD" if i in (1, 3, 5, 6) else ("MUST" if i == 2 else "MAY"),
            "SendMessage" if i == 3 else "GetTask", ["core", "history", "multi-operation"])
    add("CORE-MULTI-005", "MUST", "SendMessage", ["core", "multi-turn", "multi-operation"])
    add("CORE-MULTI-006", "MUST", "SendMessage", ["core", "multi-turn", "error", "multi-operation"])
    return R


CAP_TAG = {"streaming": "streaming", "push-notification": "pushNotifications", "agent-card": "extendedAgentCard"}


def validate_response(resp, req, schema):
    if req["expected_error"] is not None:                       # error_binding.py, jsonrpc branch
        if resp.success:
            return ["Expected %s but operation succeeded" % req["expected_error"]]
        code = ERR[req["expected_error"]]
        if resp.error_code != code:
            return ["Expected error code %s (%s), got %s" % (code, req["expected_error"], resp.error_code)]
        return []
    if not resp.success:
        return ["Operation failed: %s" % resp.error]
    errs = []
    if req["schema"]:
        errs += schema.validate_jsonrpc(resp.raw_response, req["schema"])
    for v in req["validators"]:
        errs += v(resp, "jsonrpc")
    return errs


def run_generic(client, card, schema):
    """test_requirements.py: requirements with an operation and without the multi-operation tag."""
    out = []
    caps = card.get("capabilities") or {}
    for req in CORE_REQUIREMENTS():
        if req["operation"] is None or "multi-operation" in req["tags"]:
            continue                                            # left to the dedicated modules
        rid = "generic:" + req["id"]
        missing = [t for t in req["tags"] if t in CAP_TAG and not caps.get(CAP_TAG[t])]
        if missing:
            out.append((rid, req["level"], "SKIP", "capability not declared: %s" % missing))
            continue
        try:
            resp = execute_operation(client, req)
            errs = validate_response(resp, req, schema)
        except Skip as e:
            out.append((rid, req["level"], "SKIP", str(e)))
            continue
        except Crash as e:
            out.append((rid, req["level"], "ERROR", str(e)))
            continue
        if not errs:
            out.append((rid, req["level"], "PASS", ""))
        else:                                                   # MUST: fail; SHOULD/MAY: xfail
            out.append((rid, req["level"], "FAIL" if req["level"] == "MUST" else "XFAIL", "; ".join(errs)[:300]))
    return out


# ---------------------------------------------------------------------------
# Part B: dedicated modules
#   tests/compatibility/_task_helpers.py, core_operations/test_task_lifecycle.py, core_operations/test_task_history.py
# ---------------------------------------------------------------------------
TERMINAL_JSON = {"TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED", "TASK_STATE_REJECTED"}


def _result(resp):
    d = resp.raw_response
    r = d.get("result", d) if isinstance(d, dict) else {}
    return r if isinstance(r, dict) else {}


def task_state_errors(resp, expected):          # _json.validate_task_state (jsonrpc unwrap)
    task = _result(resp).get("task")
    if not isinstance(task, dict):
        return ["Response result does not contain a task, cannot check state '%s'" % expected]
    actual = task.get("status", {}).get("state", "")
    return [] if actual == expected else ["Expected task state '%s' but got '%s'" % (expected, actual)]


def extract_history(resp):
    r = _result(resp)
    t = r.get("task", r)
    return t.get("history", []) if isinstance(t, dict) else []


def history_texts(history):
    out = []
    for m in history:
        for p in (m.get("parts", []) if isinstance(m, dict) else []):
            if isinstance(p, dict) and p.get("text"):
                out.append(p["text"])
    return out


def is_terminal(resp):                          # test_task_lifecycle._is_terminal_status, jsonrpc branch
    r = resp.raw_response
    if not isinstance(r, dict):
        return False
    result = r.get("result", {})
    task = result.get("task", result) if isinstance(result, dict) else {}
    if isinstance(task, dict):
        st = task.get("status", {})
        return (st.get("state", "") if isinstance(st, dict) else "") in TERMINAL_JSON
    return False


class TaskInfo:
    def __init__(self, task_id, context_id):
        self.task_id, self.context_id = task_id, context_id


def _send_and_validate(client, prefix, expected):
    msg = {"role": "ROLE_USER", "parts": [{"text": "TCK prerequisite task creation"}], "messageId": tck_id(prefix)}
    resp = client.send_message(message=msg)
    if not resp.success:
        raise Skip("send_message failed: %s" % resp.error)
    if not resp.task_id:
        raise Skip("Could not extract task ID from send_message response")
    e = task_state_errors(resp, expected)
    if e:
        raise Skip(e[0])
    return TaskInfo(resp.task_id, resp.context_id)


def create_completed_task(c):
    return _send_and_validate(c, "complete-task", "TASK_STATE_COMPLETED")


def create_working_task(c):
    return _send_and_validate(c, "input-required", "TASK_STATE_INPUT_REQUIRED")


def create_multiturn_task(c):
    info = create_working_task(c)
    r = c.send_message(message={"role": "ROLE_USER", "parts": [{"text": "TCK follow-up for history"}],
                                "messageId": tck_id("complete-task"), "taskId": info.task_id})
    if not r.success:
        raise Skip("Follow-up send_message failed: %s" % r.error)
    e = task_state_errors(r, "TASK_STATE_COMPLETED")
    if e:
        raise Skip(e[0])
    return info


HISTORY_MESSAGES = ["TCK history message 1", "TCK history message 2"]


def create_multiturn_task_with_history(c):
    info = create_working_task(c)
    for i, text in enumerate(HISTORY_MESSAGES, start=1):
        r = c.send_message(message={"role": "ROLE_USER", "parts": [{"text": text}],
                                    "messageId": "%s-%d" % (tck_id("input-required"), i), "taskId": info.task_id})
        if not r.success:
            raise Skip("Follow-up send_message failed: %s" % r.error)
    r = c.send_message(message={"role": "ROLE_USER", "parts": [{"text": "TCK complete after history"}],
                                "messageId": tck_id("complete-task"), "taskId": info.task_id})
    if not r.success:
        raise Skip("Completion send_message failed: %s" % r.error)
    e = task_state_errors(r, "TASK_STATE_COMPLETED")
    if e:
        raise Skip(e[0])
    return info


def expected_error_errors(resp, name):
    if resp.success:
        return ["Expected %s but operation succeeded" % name]
    return [] if resp.error_code == ERR[name] else ["Expected error code %s (%s), got %s" % (ERR[name], name, resp.error_code)]


def t_get_001(c):
    info = create_completed_task(c)
    r = c.get_task(id=info.task_id)
    if not r.success:
        return ["GetTask failed: %s" % r.error]
    return [] if r.task_id == info.task_id else ["GetTask returned task ID %r, expected %r" % (r.task_id, info.task_id)]


def t_cancel_001(c):
    info = create_working_task(c)
    r = c.cancel_task(id=info.task_id)
    if not r.success:
        return ["CancelTask returned error: %s" % r.error]
    return [] if r.task_id == info.task_id else ["CancelTask returned task ID %r" % r.task_id]


def t_cancel_002(c):
    info = create_completed_task(c)
    g = c.get_task(id=info.task_id)
    if not g.success:
        raise Skip("GetTask failed: %s" % g.error)
    if not is_terminal(g):
        raise Skip("Task did not reach a terminal state")
    return expected_error_errors(c.cancel_task(id=info.task_id), "TaskNotCancelableError")


def t_send_002(c):
    info = create_completed_task(c)
    g = c.get_task(id=info.task_id)
    if not g.success:
        raise Skip("GetTask failed: %s" % g.error)
    if not is_terminal(g):
        raise Skip("Task did not reach a terminal state")
    r = c.send_message(message={"role": "ROLE_USER", "parts": [{"text": "Follow-up to terminal task"}],
                                "messageId": tck_id("terminal"), "taskId": info.task_id})
    return ["SendMessage to a terminal task should return an error, but succeeded"] if r.success else []


def t_multi_005(c):
    info = create_working_task(c)
    if not info.context_id:
        raise Skip("Original task did not include a contextId")
    r = c.send_message(message={"role": "ROLE_USER", "parts": [{"text": "Follow-up message"}],
                                "messageId": tck_id("infer-ctx"), "taskId": info.task_id})
    return [] if r.success else ["SendMessage with taskId failed: %s" % r.error]


def t_multi_006(c):
    info = create_completed_task(c)
    r = c.send_message(message={"role": "ROLE_USER", "parts": [{"text": "Mismatched context test"}],
                                "messageId": tck_id("mismatch"), "taskId": info.task_id,
                                "contextId": tck_id("wrong-context")})
    return ["SendMessage with mismatching contextId should return an error, but succeeded"] if r.success else []


def t_hist_001(c):
    info = create_multiturn_task(c)
    r = c.get_task(id=info.task_id, history_length=0)
    if not r.success:
        return ["GetTask failed: %s" % r.error]
    h = extract_history(r)
    return ["historyLength=0 returned %d history message(s)" % len(h)] if h else []


def t_hist_002(c):
    info = create_multiturn_task(c)
    r = c.get_task(id=info.task_id, history_length=1)
    if not r.success:
        return ["GetTask failed: %s" % r.error]
    h = extract_history(r)
    return ["historyLength=1 returned %d message(s)" % len(h)] if len(h) > 1 else []


def t_hist_003(c):
    info = create_working_task(c)
    r = c.send_message(message={"role": "ROLE_USER", "parts": [{"text": "Follow-up with no history"}],
                                "messageId": tck_id("complete-task"), "taskId": info.task_id},
                       configuration={"historyLength": 0})
    if not r.success:
        return ["SendMessage failed: %s" % r.error]
    h = extract_history(r)
    return ["SendMessage historyLength=0 returned %d history message(s)" % len(h)] if h else []


def t_hist_004(c):
    info = create_multiturn_task(c)
    r = c.get_task(id=info.task_id, history_length=10)
    if not r.success:
        return ["GetTask failed: %s" % r.error]
    return [] if extract_history(r) else ["historyLength=10 returned no history"]


def t_hist_005(c):
    info = create_multiturn_task_with_history(c)
    r = c.get_task(id=info.task_id, history_length=10)
    if not r.success:
        return ["GetTask failed: %s" % r.error]
    h = extract_history(r)
    if len(h) < 2:
        return ["Need at least 2 history messages, got %d" % len(h)]
    found = [t for t in history_texts(h) if t in HISTORY_MESSAGES]
    if len(found) < 2:
        return ["Could not find enough known messages; found %s" % history_texts(h)]
    return [] if found == HISTORY_MESSAGES else ["History not in chronological order: %s" % found]


def t_hist_006(c):
    info = create_multiturn_task_with_history(c)
    r = c.get_task(id=info.task_id, history_length=10)
    if not r.success:
        return ["GetTask failed: %s" % r.error]
    h = extract_history(r)
    if not h:
        return ["GetTask returned no history"]
    texts = history_texts(h)
    return ["Expected %r not in history" % t for t in HISTORY_MESSAGES if t not in texts]


DEDICATED = [  # (check id, level, function); MUST -> FAIL, SHOULD/MAY -> XFAIL
    ("lifecycle:CORE-GET-001", "MUST", t_get_001), ("lifecycle:CORE-CANCEL-001", "MUST", t_cancel_001),
    ("lifecycle:CORE-CANCEL-002", "MUST", t_cancel_002), ("lifecycle:CORE-SEND-002", "MUST", t_send_002),
    ("lifecycle:CORE-MULTI-005", "MUST", t_multi_005), ("lifecycle:CORE-MULTI-006", "MUST", t_multi_006),
    ("history:CORE-HIST-001", "SHOULD", t_hist_001), ("history:CORE-HIST-002", "MUST", t_hist_002),
    ("history:CORE-HIST-003", "SHOULD", t_hist_003), ("history:CORE-HIST-004", "MAY", t_hist_004),
    ("history:CORE-HIST-005", "SHOULD", t_hist_005), ("history:CORE-HIST-006", "SHOULD", t_hist_006),
]


def run_dedicated(client, card, table):
    out = []
    import inspect
    for cid, level, fn in table:
        try:
            errs = fn(client, card) if len(inspect.signature(fn).parameters) == 2 else fn(client)
        except Skip as e:
            out.append((cid, level, "SKIP", str(e)))
            continue
        except Crash as e:
            out.append((cid, level, "ERROR", str(e)))
            continue
        if not errs:
            out.append((cid, level, "PASS", ""))
        else:
            out.append((cid, level, "FAIL" if level == "MUST" else "XFAIL", "; ".join(errs)[:300]))
    return out


# ---------------------------------------------------------------------------
# Part B-2: core_operations/test_error_handling.py (JSON-RPC tests only), validators/jsonrpc/error_validator.py,
#           validators/error_info.py
# ---------------------------------------------------------------------------
A2A_REASONS = {"TASK_NOT_FOUND", "TASK_NOT_CANCELABLE", "PUSH_NOTIFICATION_NOT_SUPPORTED", "UNSUPPORTED_OPERATION",
               "CONTENT_TYPE_NOT_SUPPORTED", "INVALID_AGENT_RESPONSE", "EXTENDED_AGENT_CARD_NOT_CONFIGURED",
               "EXTENSION_SUPPORT_REQUIRED", "VERSION_NOT_SUPPORTED"}
ERRORINFO_TYPE = "type.googleapis.com/google.rpc.ErrorInfo"
JSONRPC_ERROR_SCHEMA = {"type": "object", "required": ["code", "message"],
                        "properties": {"code": {"type": "integer"}, "message": {"type": "string"}, "data": {}},
                        "additionalProperties": False}


def raw_call(client, method, params, headers=None):
    """_jsonrpc_call: httpx.post(base_url, ...) -- the exact interface URL, params sent as given."""
    h = {"Content-Type": "application/json", "A2A-Version": "1.0"}
    h.update(headers or {})
    base = client.url.rstrip("/") if client.mode == "asis" else client.url
    st, rh, body = client.sut.handle("POST", base, h, json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode())
    try:
        return json.loads(body.decode("utf-8"))
    except Exception:
        raise Crash("HTTP %s, body not JSON" % st)


def jsonrpc_error_errors(body, name):          # validate_jsonrpc_error
    code = ERR[name]
    if "error" not in body:
        return ["Response does not contain an 'error' field"]
    e = body["error"]
    if not isinstance(e, dict):
        return ["Error field is not an object"]
    if "code" not in e or not isinstance(e["code"], int):
        return ["Error code missing or not an integer"]
    return [] if e["code"] == code else ["Error code mismatch: expected %s (%s), got %s" % (name, code, e["code"])]


def error_info_errors(details):                 # validate_error_info, no expected_reason
    if not isinstance(details, list):
        return ["Error details must be an array"]
    for i, it in enumerate(details):
        if not isinstance(it, dict):
            return ["Error detail %d must be an object" % i]
        if not isinstance(it.get("@type"), str) or not it["@type"]:
            return ["Error detail %d must include a non-empty @type string" % i]
    ei = next((it for it in details if it.get("@type") == ERRORINFO_TYPE), None)
    if ei is None:
        return ["Array must contain a google.rpc.ErrorInfo entry"]
    if ei.get("domain", "") != "a2a-protocol.org":
        return ["ErrorInfo domain must be 'a2a-protocol.org'"]
    r = ei.get("reason", "")
    if not isinstance(r, str) or r not in A2A_REASONS:
        return ["ErrorInfo reason %r is not a recognised A2A error reason" % r]
    return []


def t_err_001(c):
    body = raw_call(c, "NonExistentMethod", {})
    if "error" not in body:
        raise Skip("Server did not return an error for unknown method")
    e = body["error"]
    return [x for x, k in (("JSON-RPC error must have 'code'", "code"), ("JSON-RPC error must have 'message'", "message"))
            if k not in e]


def t_err_002(c):
    return [] if "error" in raw_call(c, "SendMessage", {}) else ["Malformed request must return an error"]


def t_cap_001(c, card):
    if (card.get("capabilities") or {}).get("pushNotifications"):
        raise Skip("Agent supports push notifications")
    r = c.call("CreateTaskPushNotificationConfig", {"task_id": "t", "url": "https://example.com"})
    return expected_error_errors(r, "PushNotificationNotSupportedError")


def t_cap_002(c, card):
    if (card.get("capabilities") or {}).get("streaming"):
        raise Skip("Agent supports streaming")
    msg = {"role": "ROLE_USER", "parts": [{"text": "stream test"}], "messageId": tck_id("cap-stream")}
    return jsonrpc_error_errors(raw_call(c, "SendStreamingMessage", {"message": msg}), "UnsupportedOperationError")


def t_cap_004(c, card):
    exts = (card.get("capabilities") or {}).get("extensions", [])
    if not any(e.get("uri") == "urn:a2a:tck:required-extension" and e.get("required") for e in exts):
        raise Skip("Agent card does not declare urn:a2a:tck:required-extension as required")
    msg = {"role": "ROLE_USER", "parts": [{"text": "extension test"}], "messageId": tck_id("cap-ext-004-jsonrpc")}
    return jsonrpc_error_errors(raw_call(c, "SendMessage", {"message": msg}), "ExtensionSupportRequiredError")


def t_cap_003(c, card):
    if (card.get("capabilities") or {}).get("extendedAgentCard"):
        raise Skip("Agent supports extended agent card")
    return expected_error_errors(c.call("GetExtendedAgentCard", {}), "UnsupportedOperationError")


def t_card_ext(c, card):
    if not (card.get("capabilities") or {}).get("extendedAgentCard"):
        raise Skip("Agent does not declare extendedAgentCard capability")
    raise Skip("not transcribed (extendedAgentCard is false on the SUT)")


def t_ver_002(c):
    msg = {"role": "ROLE_USER", "parts": [{"text": "version test"}], "messageId": tck_id("ver-002")}
    return jsonrpc_error_errors(raw_call(c, "SendMessage", {"message": msg}, {"A2A-Version": "99.0"}),
                                "VersionNotSupportedError")


def t_ver_003(c):
    msg = {"role": "ROLE_USER", "parts": [{"text": "empty version test"}], "messageId": tck_id("ver-003")}
    body = raw_call(c, "SendMessage", {"message": msg}, {"A2A-Version": ""})
    return [] if ("result" in body or "error" in body) else ["Server must return result or error"]


def _nonexistent_error(c, name):
    r = c.get_task(id=tck_id(name))
    body = r.raw_response
    if not isinstance(body, dict) or "error" not in body:
        raise Skip("Server did not return a JSON-RPC error for non-existent task")
    return body["error"]


def t_jsonrpc_err_001(c):
    e = _nonexistent_error(c, "nonexistent-err-test")
    v = validator_for(JSONRPC_ERROR_SCHEMA)(JSONRPC_ERROR_SCHEMA)
    errs = [x.message for x in v.iter_errors(e)]
    return errs[:1]                              # jsonschema.validate raises on the best match only


def t_jsonrpc_err_002(c):
    code = _nonexistent_error(c, "nonexistent-err-range").get("code")
    if code is not None and isinstance(code, int) and not (-32099 <= code <= -32001 or -32700 <= code <= -32600):
        return ["Error code %s not in A2A or JSON-RPC range" % code]
    return []


def t_jsonrpc_sse_002(c):
    code = _nonexistent_error(c, "nonexistent-mapping-test").get("code")
    return [] if code == -32001 else ["TaskNotFoundError should map to -32001, got %s" % code]


def t_jsonrpc_err_003(c):
    data = _nonexistent_error(c, "nonexistent-errinfo-test").get("data")
    if data is not None and not isinstance(data, list):
        return ["error.data must be an array"]
    if isinstance(data, list):
        return error_info_errors(data)
    return []


def _with_card(fn):
    def f(c, card=None):
        return fn(c, card)
    return f


DEDICATED_ERR = [  # all in @must classes (assert_and_record), whatever the requirement's own level
    ("errors:CORE-ERR-001", "MUST", t_err_001), ("errors:CORE-ERR-002", "MUST", t_err_002),
    ("errors:CORE-CAP-001", "MUST", t_cap_001), ("errors:CORE-CAP-002", "MUST", t_cap_002),
    ("errors:CORE-CAP-004", "MUST", t_cap_004), ("errors:CORE-CAP-003", "MUST", t_cap_003),
    ("errors:CARD-EXT-002", "MUST", t_card_ext), ("errors:CARD-EXT-001", "MUST", t_card_ext),
    ("errors:VER-SERVER-002", "MUST", t_ver_002), ("errors:VER-SERVER-003", "MUST", t_ver_003),
    ("errors:JSONRPC-ERR-001", "MUST", t_jsonrpc_err_001), ("errors:JSONRPC-ERR-002", "MUST", t_jsonrpc_err_002),
    ("errors:JSONRPC-SSE-002", "MUST", t_jsonrpc_sse_002), ("errors:JSONRPC-ERR-003", "MUST", t_jsonrpc_err_003),
]


# ---------------------------------------------------------------------------
# Part B-3: jsonrpc/test_error_codes.py, jsonrpc/test_error_info.py
# ---------------------------------------------------------------------------
WELL_KNOWN = {"type.googleapis.com/google.rpc." + n for n in (
    "ErrorInfo", "RetryInfo", "DebugInfo", "QuotaFailure", "PreconditionFailure", "BadRequest", "RequestInfo",
    "ResourceInfo", "Help", "LocalizedMessage")}   # error_details_pb2 message types (approximation, by name)


def _details_errors(details):
    if not isinstance(details, list):
        return ["Error details must be an array"]
    out = []
    for i, it in enumerate(details):
        if not isinstance(it, dict):
            out.append("Error detail %d must be an object" % i)
        elif not isinstance(it.get("@type"), str) or not it["@type"]:
            out.append("Error detail %d must include a non-empty @type string" % i)
    return out


def ec_task_not_found(c):
    body = c.get_task(id=tck_id("nonexistent-error-code-001")).raw_response
    if "error" not in body:
        raise Skip("no error")
    return jsonrpc_error_errors(body, "TaskNotFoundError")


def ec_not_cancelable(c):
    body = c.cancel_task(id=tck_id("nonexistent-error-code-002")).raw_response
    if "error" not in body:
        raise Skip("no error")
    code = body["error"].get("code")
    return [] if code in (-32001, -32002) else ["CancelTask on non-existent task: got %s" % code]


def ec_push(c, card):
    if (card.get("capabilities") or {}).get("pushNotifications"):
        raise Skip("push supported")
    body = c.call("CreateTaskPushNotificationConfig", {"task_id": tck_id("error-code-003"), "url": "https://example.com"}).raw_response
    if not isinstance(body, dict) or "error" not in body:
        raise Skip("no error")
    return jsonrpc_error_errors(body, "PushNotificationNotSupportedError")


def ec_unsupported(c, card):
    if (card.get("capabilities") or {}).get("streaming"):
        raise Skip("streaming supported")
    msg = {"role": "ROLE_USER", "parts": [{"text": "error code test"}], "messageId": tck_id("error-code-004")}
    body = raw_call(c, "SendStreamingMessage", {"message": msg})
    if "error" not in body:
        raise Skip("no error")
    return jsonrpc_error_errors(body, "UnsupportedOperationError")


def ec_content_type(c):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": {
        "role": "ROLE_USER", "parts": [{"text": "content type test"}], "messageId": tck_id("error-code-005")}}}
    base = c.url.rstrip("/") if c.mode == "asis" else c.url
    st, h, body = c.sut.handle("POST", base, {"Content-Type": "text/plain", "A2A-Version": "1.0"},
                               json.dumps(payload).encode())
    try:
        b = json.loads(body.decode("utf-8"))
    except Exception:
        raise Skip("HTTP %s instead of a JSON-RPC error" % st if st >= 400 else "non-JSON response")
    if "error" not in b:
        raise Skip("no error")
    return jsonrpc_error_errors(b, "ContentTypeNotSupportedError")


def ec_version(c):
    msg = {"role": "ROLE_USER", "parts": [{"text": "version error code test"}], "messageId": tck_id("error-code-009")}
    body = raw_call(c, "SendMessage", {"message": msg}, {"A2A-Version": "99.0"})
    if "error" not in body:
        return ["Server MUST return VersionNotSupportedError (-32009), but processed the request normally"]
    return jsonrpc_error_errors(body, "VersionNotSupportedError")


def _range(c, trig):
    if trig == "get_task":
        body = c.get_task(id=tck_id("range-check-001")).raw_response
    elif trig == "cancel_task":
        body = c.cancel_task(id=tck_id("range-check-002")).raw_response
    else:
        body = raw_call(c, "SendMessage", {"message": {"role": "ROLE_USER", "parts": [{"text": "range test"}],
                                                       "messageId": tck_id("range-check-003")}}, {"A2A-Version": "99.0"})
    if "error" not in body:
        raise Skip("no error for %s" % trig)
    code = body["error"].get("code")
    if not isinstance(code, int):
        raise Skip("code not int")
    return [] if (-32099 <= code <= -32001 or -32700 <= code <= -32600) else ["code %s out of range" % code]


def ei_present_data(c):
    body = c.get_task(id=tck_id("nonexistent-errinfo-001")).raw_response
    if not isinstance(body, dict) or "error" not in body:
        return ["Server did not return a JSON-RPC error for a non-existent task"]   # pytest.fail
    e = body["error"]
    return _details_errors(e["data"]) if "data" in e else []


def ei_well_known(c):
    body = c.get_task(id=tck_id("nonexistent-errinfo-001")).raw_response
    if not isinstance(body, dict) or "error" not in body:
        return ["Server did not return a JSON-RPC error for a non-existent task"]
    data = body["error"].get("data", [])
    if not data or _details_errors(data):
        raise Skip("Optional error data is absent/empty or invalid")
    return [] if any(it["@type"] in WELL_KNOWN for it in data) else ["Error details should use well-known google.rpc types"]


DEDICATED_EC = [
    ("error_codes:SSE-002/task_not_found", "MUST", ec_task_not_found),
    ("error_codes:SSE-002/not_cancelable", "MUST", ec_not_cancelable),
    ("error_codes:SSE-002/push", "MUST", ec_push),
    ("error_codes:SSE-002/unsupported", "MUST", ec_unsupported),
    ("error_codes:SSE-002/content_type", "MUST", ec_content_type),
    ("error_codes:SSE-002/version", "MUST", ec_version),
    ("error_codes:range/GetTask", "MUST", lambda c: _range(c, "get_task")),
    ("error_codes:range/CancelTask", "MUST", lambda c: _range(c, "cancel_task")),
    ("error_codes:range/version", "MUST", lambda c: _range(c, "version_error")),
    ("error_info:JSONRPC-ERR-001", "MUST", ei_present_data),
    ("error_info:JSONRPC-ERR-003", "SHOULD", ei_well_known),
]


# ---------------------------------------------------------------------------
# Part B-4: core_operations/test_data_model.py (JSON-RPC)
# ---------------------------------------------------------------------------
import re as _re
_SNAKE = _re.compile(r"^[a-z]+(_[a-z]+)+$")
_ISOZ = _re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")


def _keys(o, acc):
    if isinstance(o, dict):
        acc.update(o.keys())
        for v in o.values():
            _keys(v, acc)
    elif isinstance(o, list):
        for i in o:
            _keys(i, acc)


def _vals(o, key, acc):
    if isinstance(o, dict):
        if key in o:
            acc.append(o[key])
        for v in o.values():
            _vals(v, key, acc)
    elif isinstance(o, list):
        for i in o:
            _vals(i, key, acc)


def run_data_model(client, schema):
    out = []
    r = client.send_message(message={"role": "ROLE_USER", "parts": [{"text": "Hello from TCK data model test"}],
                                     "messageId": tck_id("dm-test-001")})
    raw = r.raw_response if (r.success and r.raw_response is not None) else None
    ids = ["DM-TASK-001", "DM-TASK-002", "DM-MSG-001", "DM-MSG-002", "DM-PART-001", "DM-ART-001", "DM-STATUS-001",
           "DM-SERIAL-004"]
    if raw is None:
        return [("data_model:" + i, "MUST", "SKIP", "No successful send_message responses")
                for i in ids + ["DM-SERIAL-001", "DM-SERIAL-002", "DM-SERIAL-003"]]
    errs = schema.validate_jsonrpc(raw, "Send Message Response")
    for i in ids:     # one schema run, recorded under eight requirement ids
        out.append(("data_model:" + i, "MUST", "PASS" if not errs else "FAIL", "; ".join(errs)[:300]))
    k = set()
    _keys(raw, k)
    sn = {x for x in k if _SNAKE.match(x)}
    out.append(("data_model:DM-SERIAL-001", "MUST", "FAIL" if sn else "PASS", "snake_case keys %s" % sn if sn else ""))
    e2 = []
    for key in ("state", "role"):
        v = []
        _vals(raw, key, v)
        e2 += ["Enum %s not a string: %r" % (key, x) for x in v if not isinstance(x, str)]
    out.append(("data_model:DM-SERIAL-002", "MUST", "FAIL" if e2 else "PASS", "; ".join(e2)))
    e3, found = [], False
    for key in ("timestamp", "createdAt", "updatedAt", "statusTimestamp"):
        v = []
        _vals(raw, key, v)
        for ts in v:
            if ts is None:
                continue
            found = True
            if not isinstance(ts, str) or not _ISOZ.match(ts):
                e3.append("Timestamp %s not ISO 8601 Z: %r" % (key, ts))
    out.append(("data_model:DM-SERIAL-003", "MUST", "FAIL" if e3 else ("PASS" if found else "SKIP"),
                "; ".join(e3) if e3 else ("" if found else "No timestamps found")))
    # DM-SERIAL-005 (SHOULD): extra fields ignored, raw post to the exact interface URL
    body = raw_call(client, "SendMessage", {"message": {"role": "ROLE_USER", "parts": [{"text": "unrecognized field test"}],
                                                        "messageId": tck_id("dm-serial-005-jsonrpc"),
                                                        "tckUnknownField": "should-be-ignored"}, "tckExtraParam": 42})
    out.append(("data_model:DM-SERIAL-005", "SHOULD", "XFAIL" if "error" in body else "PASS",
                "rejected: %s" % body.get("error") if "error" in body else ""))
    return out


# ---------------------------------------------------------------------------
# Part B-5: core_operations/test_artifacts.py, validators/payload.validate_artifact_structure, _json part getters
# ---------------------------------------------------------------------------
def _part_type(p):
    if isinstance(p, dict):
        for k in ("text", "raw", "url", "data"):
            if p.get(k):
                return k
    return None


def _send_prefix(c, prefix):
    r = c.send_message(message={"role": "ROLE_USER", "parts": [{"text": "TCK artifact test"}], "messageId": tck_id(prefix)})
    if not r.success:
        raise Skip("send_message failed: %s" % r.error)
    return r


def _artifacts(r):
    t = _result(r).get("task", {})
    return t.get("artifacts", []) if isinstance(t, dict) else []


def _artifact_structure(r, expected):
    errs = []
    arts = _artifacts(r)
    if not arts:
        return ["Response contains no artifacts"], None
    a = arts[0]
    if not (a.get("artifactId") if isinstance(a, dict) else None):
        errs.append("Artifact is missing artifactId")
    parts = a.get("parts", []) if isinstance(a, dict) else []
    if not parts:
        return errs + ["Artifact has no parts"], None
    if _part_type(parts[0]) != expected:
        errs.append("Expected part type %r, got %r" % (expected, _part_type(parts[0])))
    return errs, parts[0]


def a_text(c):
    errs, p = _artifact_structure(_send_prefix(c, "artifact-text"), "text")
    if p is not None and p.get("text") != "Generated text content":
        errs.append("text %r" % p.get("text"))
    return errs


def _file_like(c, prefix, allowed):
    r = _send_prefix(c, prefix)
    arts = _artifacts(r)
    if not arts:
        return ["Response contains no artifacts"]
    a, errs = arts[0], []
    if not a.get("artifactId"):
        errs.append("Artifact is missing artifactId")
    parts = a.get("parts", [])
    if not parts:
        return errs + ["Artifact has no parts"]
    p = parts[0]
    if _part_type(p) not in allowed:
        errs.append("part type %r" % _part_type(p))
    if (p.get("filename") or None) != "output.txt":
        errs.append("filename %r" % p.get("filename"))
    if (p.get("mediaType") or None) != "text/plain":
        errs.append("mediaType %r" % p.get("mediaType"))
    return errs


def a_data(c):
    errs, p = _artifact_structure(_send_prefix(c, "artifact-data"), "data")
    if p is not None and p.get("data") != {"key": "value", "count": 42}:
        errs.append("data %r" % p.get("data"))
    return errs


def a_message(c):
    r = _send_prefix(c, "message-response")
    m = _result(r).get("message")
    if m is None:
        return ["Expected a Message response, but got a Task or no payload"]
    parts = m.get("parts", []) if isinstance(m, dict) else []
    if not parts:
        return ["Message has no parts"]
    return [] if parts[0].get("text") == "Direct message response" else ["text %r" % parts[0].get("text")]


DEDICATED_ART = [
    ("artifacts:DM-ART-001/text", "MUST", a_text),
    ("artifacts:DM-ART-001/file", "MUST", lambda c: _file_like(c, "artifact-file", ("raw", "url"))),
    ("artifacts:DM-ART-001/file-url", "MUST", lambda c: _file_like(c, "artifact-file-url", ("url",))),
    ("artifacts:DM-ART-001/data", "MUST", a_data),
    ("artifacts:DM-MSG-001/message", "MUST", a_message),
]


# ---------------------------------------------------------------------------
# Part B-6: core_operations/test_transport_behavior.py (JSON-RPC classes)
# ---------------------------------------------------------------------------
def run_transport(client, schema):
    out = []
    r = client.send_message(message={"role": "ROLE_USER", "parts": [{"text": "Hello from TCK transport test"}],
                                     "messageId": tck_id("transport-test-001")})
    e = schema.validate_jsonrpc(r.raw_response, "Send Message Response")
    out.append(("transport:JSONRPC-FMT-001", "MUST", "FAIL" if e else "PASS", "; ".join(e)[:300]))
    ct = next((v for k, v in r.headers.items() if k.lower() == "content-type"), "")
    out.append(("transport:JSONRPC-FMT-002", "MUST", "PASS" if "application/json" in ct else "FAIL",
                "" if "application/json" in ct else "Content-Type %r" % ct))
    # JSONRPC-SVC-001 compares the TCK's own OperationType values with the spec's list; the SUT is not consulted
    out.append(("transport:JSONRPC-SVC-001", "MUST", "PASS", "checks the TCK's own method list, not the SUT"))
    base = client.url.rstrip("/") if client.mode == "asis" else client.url
    st, h, body = client.sut.handle("POST", base, {"Content-Type": "application/json", "A2A-Version": "1.0",
                                                   "A2A-Extensions": "https://example.com/ext/v1,https://example.com/ext/v2"},
                                    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": {
                                        "role": "ROLE_USER", "parts": [{"text": "Extensions header test"}],
                                        "messageId": tck_id("jsonrpc-svc-002-ext")}}}).encode())
    out.append(("transport:JSONRPC-SVC-002", "MUST", "FAIL" if st >= 500 else "PASS", "HTTP %s" % st if st >= 500 else ""))
    return out


# ---------------------------------------------------------------------------
# Part B-7: agent_card/test_agent_card.py, agent_card/test_agent_card_caching.py
# ---------------------------------------------------------------------------
CARD_REQUIRED = {"name", "description", "version", "capabilities", "skills", "supportedInterfaces",
                 "defaultInputModes", "defaultOutputModes"}
STANDARD_BINDINGS = {"JSONRPC", "GRPC", "HTTP+JSON"}


def _strip_ap(node):
    if isinstance(node, dict):
        if node.get("additionalProperties") is False:
            del node["additionalProperties"]
        for v in node.values():
            _strip_ap(v)
    elif isinstance(node, list):
        for v in node:
            _strip_ap(v)
    return node


def run_card(sut, card, schema):
    out = []
    ok = isinstance(card, dict)
    out.append(("card:CARD-DISC-001", "MUST", "PASS" if ok else "FAIL", ""))
    d = schema._definition("Agent Card")
    r = _strip_ap(schema._resolve(d))
    e = ["%s: %s" % (list(x.absolute_path), x.message) for x in validator_for(r)(r).iter_errors(card)]
    out.append(("card:CARD-STRUCT-001/schema", "MUST", "FAIL" if e else "PASS", "; ".join(e)[:300]))
    miss = CARD_REQUIRED - set(card.keys())
    out.append(("card:CARD-STRUCT-001/required", "MUST", "FAIL" if miss else "PASS", "missing %s" % miss if miss else ""))
    ifs = card.get("supportedInterfaces")
    e = [] if isinstance(ifs, list) and ifs else ["supportedInterfaces must be a non-empty list"]
    out.append(("card:CARD-PROTO-001", "MUST", "FAIL" if e else "PASS", "; ".join(e)))
    e = []
    for i, it in enumerate(ifs or []):
        e += ["Interface [%d]: %s" % (i, x) for x in schema.validate(it, "Agent Interface")]
    out.append(("card:CARD-PROTO-002", "MUST", "FAIL" if e else "PASS", "; ".join(e)[:300]))
    b = {it.get("protocolBinding") for it in (ifs or [])}
    if b - STANDARD_BINDINGS:
        out.append(("card:BIND-FIELD-001", "MUST", "SKIP", "unknown bindings"))
    else:
        out.append(("card:BIND-FIELD-001", "MUST", "PASS" if b else "FAIL", ""))
    custom = [x for x in (ifs or []) if x.get("protocolBinding") not in STANDARD_BINDINGS]
    out.append(("card:BIND-CUSTOM-001", "SHOULD", "SKIP" if not custom else "PASS", "no custom binding" if not custom else ""))
    st, h, body = sut.handle("GET", "http://sut.example/.well-known/agent-card.json", {}, b"")
    hl = {k.lower(): v for k, v in h.items()}
    cc = hl.get("cache-control")
    out.append(("cache:CARD-CACHE-001/present", "SHOULD", "PASS" if cc is not None else "FAIL", ""))   # asserts, not xfail
    out.append(("cache:CARD-CACHE-001/max-age", "SHOULD", "PASS" if "max-age" in (cc or "").lower() else "FAIL", ""))
    out.append(("cache:CARD-CACHE-002", "SHOULD", "PASS" if hl.get("etag") is not None else "FAIL", ""))
    out.append(("cache:CARD-CACHE-003", "MAY", "PASS" if hl.get("last-modified") is not None else "SKIP", ""))
    return out


def load_sut(path):
    name = "sut_%s" % uuid.uuid4().hex[:6]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fetch_card(sut):
    st, h, body = sut.handle("GET", "http://sut.example/.well-known/agent-card.json", {}, b"")
    return json.loads(body)


def run_all(sut_path, mode):
    sut = load_sut(sut_path)
    card = fetch_card(sut)
    iface = next(i for i in card.get("supportedInterfaces", []) if i.get("protocolBinding") == "JSONRPC")
    client = Client(sut, iface["url"], mode)
    schema = SchemaValidator(SCHEMA_PATH)
    results = []
    results += run_generic(client, card, schema)
    results += run_dedicated(client, card, DEDICATED)
    results += run_dedicated(client, card, DEDICATED_ERR)
    results += run_dedicated(client, card, DEDICATED_EC)
    try:                                  # module fixture: a crash makes every test of the module ERROR
        results += run_data_model(client, schema)
    except Crash as e:
        results += [("data_model:" + i, "MUST", "ERROR", str(e)) for i in (
            "DM-TASK-001", "DM-TASK-002", "DM-MSG-001", "DM-MSG-002", "DM-PART-001", "DM-ART-001", "DM-STATUS-001",
            "DM-SERIAL-004", "DM-SERIAL-001", "DM-SERIAL-002", "DM-SERIAL-003")]
        results += [("data_model:DM-SERIAL-005", "SHOULD", "PASS" if "error" not in raw_call(client, "SendMessage", {
            "message": {"role": "ROLE_USER", "parts": [{"text": "x"}], "messageId": tck_id("dm-serial-005-jsonrpc")}}) else "XFAIL", "")]
    results += run_dedicated(client, card, DEDICATED_ART)
    try:
        results += run_transport(client, schema)
    except Crash as e:
        results += [("transport:JSONRPC-FMT-001", "MUST", "ERROR", str(e)), ("transport:JSONRPC-FMT-002", "MUST", "ERROR", str(e)),
                    ("transport:JSONRPC-SVC-001", "MUST", "PASS", ""), ("transport:JSONRPC-SVC-002", "MUST", "PASS", "")]
    results += run_card(sut, card, schema)
    return results


def main(argv):
    sut_path = os.path.join(HERE, "a2a_sut_v1.py")
    modes, out_json = ["asis", "fixed"], None
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--mode":
            m = args.pop(0)
            modes = ["asis", "fixed"] if m == "both" else [m]
        elif a == "--json":
            out_json = args.pop(0)
        else:
            sut_path = a
    report = {}
    for mode in modes:
        res = run_all(sut_path, mode)
        report[mode] = [dict(zip(("check", "level", "outcome", "detail"), r)) for r in res]
        counts = {}
        for r in res:
            counts[r[2]] = counts.get(r[2], 0) + 1
        print("== mode=%s  %s" % (mode, " ".join("%s=%d" % kv for kv in sorted(counts.items()))))
        for r in res:
            print("  %-34s %-6s %-5s %s" % (r[0], r[1], r[2], r[3][:150]))
    if out_json:
        with open(out_json, "w") as f:
            json.dump({"sut": os.path.basename(sut_path), "session": SESSION, "report": report}, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
