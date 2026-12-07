#!/usr/bin/env python3
"""Public copy (2026-12-07): the five ListTasks mutants of the frozen mutants.py are held for a separate report.
Otherwise unchanged.

One-rule mutants of the frozen SUT (a2a_sut_v1.py, sha256 0b6045b6e6de4e1d...). Each mutant removes or breaks
exactly one rule of the A2A specification v1.0.1, by exact text replacement (each old string must occur once).
The frozen file is not changed; mutants are written to ../runs/mutants/<name>.py.

Usage: python3 -I -B mutants.py   (writes the files and prints name, rule, sha256)
"""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "a2a_sut_v1.py")
OUT = os.path.join(HERE, "..", "runs", "mutants")

LAST_RETURN = "    _execute(task, m)\n    return {\"task\": _view(task, hl)}"

MUTANTS = [
    # name, spec rule removed, [(old, new)], control?  (control = a rule a check is expected to catch)
    ("send_empty_result", "3.1.1 SendMessage returns a Task or a Message (result is {})",
     [(LAST_RETURN, "    _execute(task, m)\n    return {}")], False),
    ("send_task_and_message", "3.1.1 / proto oneof: exactly one of task or message",
     [(LAST_RETURN, "    _execute(task, m)\n    return {\"task\": _view(task, hl), \"message\": _agent_msg(task, \"x\")}")], False),
    ("task_without_id", "3.4.2 the generated taskId MUST be included in the Task object",
     [("    t = {k: v for k, v in task.items() if not k.startswith(\"_\")}\n",
       "    t = {k: v for k, v in task.items() if not k.startswith(\"_\") and k != \"id\"}\n")], False),
    ("blocking_returns_working", "3.2.2 returnImmediately false/unset: wait for a terminal or interrupted state",
     [("    if ri:\n", "    if True:\n")], False),
    ("nonblocking_waits", "3.2.2 returnImmediately true: return immediately after creating the task",
     [("    if ri:\n", "    if False:\n")], False),
    ("context_id_replaced", "3.4.1 a client contextId is kept, or the request is rejected; never replaced",
     [("        task = {\"id\": str(uuid.uuid4()), \"contextId\": cid or str(uuid.uuid4()), \"history\": []}",
       "        task = {\"id\": str(uuid.uuid4()), \"contextId\": str(uuid.uuid4()), \"history\": []}")], False),
    ("state_lowercase", "5.5 enums use the ProtoJSON names (TASK_STATE_COMPLETED)",
     [("_set_state(task, \"TASK_STATE_COMPLETED\", \"Hello from TCK\")", "_set_state(task, \"completed\", \"Hello from TCK\")")],
     False),
    ("snake_case_context_id", "5.5 JSON field names are camelCase (context_id in Task)",
     [("    hist = t.pop(\"history\", [])\n", "    hist = t.pop(\"history\", [])\n    t[\"context_id\"] = t.pop(\"contextId\")\n")],
     False),
    ("followup_context_changed", "3.4.3 infer contextId from the task when only taskId is given (task moved to a new context)",
     [("        m = dict(m, contextId=task[\"contextId\"])\n    else:",
       "        task[\"contextId\"] = str(uuid.uuid4())\n        m = dict(m, contextId=task[\"contextId\"])\n    else:")], False),
    ("terminal_send_wrong_code", "3.1.1 a message to a terminal task MUST give UnsupportedOperationError (-32602 given)",
     [("            raise A2AError(\"UnsupportedOperationError\", {\"taskId\": tid, \"state\": task[\"status\"][\"state\"]})",
       "            raise A2AError(\"params\", \"task is terminal\", \"message.taskId\")")], False),
    ("cancel_keeps_state", "3.1.5 CancelTask returns the updated state (state left unchanged)",
     [("    _set_state(task, \"TASK_STATE_CANCELED\")\n    return _view(task)", "    return _view(task)")], False),
    ("ctl_get_ignores_history_length", "3.2.4 history not longer than historyLength (control: GetTask ignores it)",
     [("    hl = _int(params, \"historyLength\", lo=0)\n    return _view(_task_id(params), hl)",
       "    return _view(_task_id(params), None)")], True),
    ("errorinfo_wrong_reason", "9.5 ErrorInfo.reason names the A2A error (TaskNotFoundError sent with UNSUPPORTED_OPERATION)",
     [("        if self.kind in REASON:\n            e[\"data\"] = [{\"@type\": \"type.googleapis.com/google.rpc.ErrorInfo\", \"reason\": REASON[self.kind],",
       "        if self.kind in REASON:\n            e[\"data\"] = [{\"@type\": \"type.googleapis.com/google.rpc.ErrorInfo\", \"reason\": \"UNSUPPORTED_OPERATION\" if self.kind == \"TaskNotFoundError\" else REASON[self.kind],")],
     False),
    ("response_id_not_echoed", "JSON-RPC 2.0 section 5: the response id is the request id (always 0 here)",
     [("        return {\"jsonrpc\": \"2.0\", \"id\": rid, \"result\": result}", "        return {\"jsonrpc\": \"2.0\", \"id\": 0, \"result\": result}")],
     False),
    ("ctl_version_ignored", "3.6.2 an unsupported A2A-Version gives VersionNotSupportedError (control: version not checked)",
     [("        if _version(headers, query) is None:", "        if False:")], True),
    ("ctl_push_wrong_code", "3.3.4 push operations give PushNotificationNotSupportedError (control: -32004 given)",
     [("    \"CreateTaskPushNotificationConfig\": _unsupported(\"PushNotificationNotSupportedError\"),",
       "    \"CreateTaskPushNotificationConfig\": _unsupported(\"UnsupportedOperationError\"),")], True),
    ("task_without_status", "4.1 / DM-TASK-001 a Task has status (field dropped from every Task view)",
     [("    t = {k: v for k, v in task.items() if not k.startswith(\"_\")}\n",
       "    t = {k: v for k, v in task.items() if not k.startswith(\"_\") and k != \"status\"}\n")], False),
    ("agent_message_without_role_parts", "4.1 / DM-MSG-001 a Message has role, parts and messageId (agent messages lack role and parts)",
     [("    return {\"messageId\": str(uuid.uuid4()), \"contextId\": task[\"contextId\"], \"taskId\": task[\"id\"], \"role\": \"ROLE_AGENT\",\n            \"parts\": [{\"text\": text}]}",
       "    return {\"messageId\": str(uuid.uuid4()), \"contextId\": task[\"contextId\"], \"taskId\": task[\"id\"]}")], False),
    ("agent_part_two_contents", "4.1 / DM-PART-001 a Part carries exactly one of text, raw, url, data (agent part has text and data)",
     [("            \"parts\": [{\"text\": text}]}", "            \"parts\": [{\"text\": text, \"data\": {\"k\": 1}}]}")], False),
    ("artifact_without_id", "4.1 / DM-ART-001 an Artifact has artifactId (dropped)",
     [("        a = {\"artifactId\": str(uuid.uuid4()), \"parts\": [part]}", "        a = {\"parts\": [part]}")], False),
    ("ctl_timestamp_offset", "5.6 / DM-SERIAL-003 timestamps are UTC with Z (control: +00:00 suffix)",
     [("strftime(\"%Y-%m-%dT%H:%M:%S.\") + \"%03dZ\" % int((t % 1) * 1000)",
       "strftime(\"%Y-%m-%dT%H:%M:%S.\") + \"%03d+00:00\" % int((t % 1) * 1000)")], True),
    ("card_skill_missing_fields", "4.4 / AgentSkill requires id, name, description, tags (skill has only id)",
     [("    \"skills\": [{\"id\": \"echo\", \"name\": \"Echo\", \"description\": \"Completes each task.\", \"tags\": [\"test\"]}],",
       "    \"skills\": [{\"id\": \"echo\"}],")], False),
    ("card_interface_no_version", "4.4 / AgentInterface requires protocolVersion (dropped)",
     [("\"protocolBinding\": \"JSONRPC\", \"protocolVersion\": \"1.0\"}]", "\"protocolBinding\": \"JSONRPC\"}]")], False),
    ("ctl_card_no_description", "4.4 / AgentCard requires description (control)",
     [("    \"description\": \"A minimal A2A agent written from the specification text.\",\n", "")], True),
    # controls
    ("ctl_no_context_id", "3.4.1 a generated contextId MUST be in the response (control)",
     [("    hist = t.pop(\"history\", [])\n", "    hist = t.pop(\"history\", [])\n    t.pop(\"contextId\", None)\n")], True),
    ("ctl_task_not_found_code", "5.4 TaskNotFoundError is -32001 (control: answered -32602)",
     [("        raise A2AError(\"TaskNotFoundError\", {\"taskId\": tid})\n    return task",
       "        raise A2AError(\"params\", \"unknown task\", \"id\")\n    return task")], True),
    ("ctl_accepts_any_media", "3.1.1 an unsupported media type MUST give ContentTypeNotSupportedError (control)",
     [("        if mt is not None and mt.split(\";\")[0].strip().lower() not in INPUT_MODES:",
       "        if False:")], True),
]


def build():
    with open(SRC) as f:
        src = f.read()
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for name, rule, edits, ctl in MUTANTS:
        s = src
        for old, new in edits:
            n = s.count(old)
            assert n == 1, "%s: old text occurs %d times: %r" % (name, n, old[:60])
            s = s.replace(old, new)
        path = os.path.join(OUT, name + ".py")
        with open(path, "w") as f:
            f.write(s)
        rows.append((name, rule, ctl, hashlib.sha256(s.encode()).hexdigest()[:16], path))
    return rows


if __name__ == "__main__":
    for name, rule, ctl, h, _ in build():
        print("%-30s %s %s  %s" % (name, h, "CTL" if ctl else "   ", rule))
