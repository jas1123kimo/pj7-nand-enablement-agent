"""Use a deterministic mapping or ask a local tool-calling model to propose one."""
import json
import urllib.request

from metadata import SLOTS


def choose_mapping(model, header, fields):
    if not model:
        return dict(SLOTS)
    properties = {slot: {"type": "string", "enum": list(fields)} for slot in SLOTS}
    tool = {
        "type": "function",
        "function": {
            "name": "map_profile_fields",
            "description": "Associate every C++ Profile member with its source metadata key.",
            "parameters": {"type": "object", "properties": properties,
                           "required": list(SLOTS), "additionalProperties": False},
        },
    }
    payload = {
        "model": model, "stream": False, "tools": [tool],
        "messages": [
            {"role": "system", "content": "Call map_profile_fields once. Match each C++ member to the corresponding metadata key."},
            {"role": "user", "content": json.dumps({"cpp_header": header, "metadata_fields": list(fields)})},
        ],
    }
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as response:
        reply = json.load(response)
    message = reply.get("message") if isinstance(reply, dict) else None
    calls = message.get("tool_calls") if isinstance(message, dict) else None
    if not isinstance(calls, list) or len(calls) != 1 or not isinstance(calls[0], dict):
        raise ValueError("Expected a single model tool call")
    call = calls[0].get("function")
    if not isinstance(call, dict) or call.get("name") != "map_profile_fields":
        raise ValueError("Unexpected model tool")
    mapping = call.get("arguments")
    if mapping != SLOTS:
        raise ValueError("Proposed mapping disagrees with the firmware field contract")
    return mapping
