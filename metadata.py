"""Read PJ6 v1 fields, keeping their original page references."""
import json
import re
import sys

SLOTS = {
    "vendor": "vendor", "model": "model",
    "read": "command.read", "program": "command.program", "erase": "command.erase",
    "t_cls": "timing.tCLS", "t_wp": "timing.tWP", "t_wh": "timing.tWH",
}


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[ -~]+", value) or not value.strip():
        raise ValueError("Expected a nonempty, printable ASCII label")
    return value


def validate_value(key, value):
    if key.startswith("command."):
        if not isinstance(value, list) or not value:
            raise ValueError(f"{key}: expected a sequence of bytes")
        if any(not isinstance(x, str) or not re.fullmatch(r"0x[0-9a-fA-F]{2}", x) for x in value):
            raise ValueError(f"{key}: invalid command byte")
        return [f"0x{int(x, 16):02X}" for x in value]
    if key.startswith("timing."):
        if not isinstance(value, dict) or value.get("bound") not in ("min", "max"):
            raise ValueError(f"{key}: expected min or max")
        ns = value.get("ns")
        if type(ns) not in (int, float) or not (0 < ns <= sys.float_info.max):
            raise ValueError(f"{key}: expected positive finite nanoseconds")
        return {"bound": value["bound"], "ns": float(ns), "condition": label(value.get("condition"))}
    return label(value)


def load_profile(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("schema_version") != "1.0" or doc.get("synthetic_demo") is not True:
        raise ValueError("Expected synthetic PJ6 metadata version 1.0")
    fields = doc.get("fields")
    if not isinstance(fields, dict):
        raise ValueError("Missing PJ6 fields")
    values, sources = {}, {}
    for key in SLOTS.values():
        entry = fields.get(key)
        if not isinstance(entry, dict) or not isinstance(entry.get("sources"), list) or not entry["sources"]:
            raise ValueError(f"{key}: missing page evidence")
        for source in entry["sources"]:
            if not isinstance(source, dict) or type(source.get("page")) is not int or source["page"] < 1:
                raise ValueError(f"{key}: invalid page")
            if not isinstance(source.get("quote"), str) or not source["quote"].strip():
                raise ValueError(f"{key}: missing quote")
        values[key] = validate_value(key, entry.get("value"))
        sources[key] = entry["sources"]
    return values, sources
