"""Map C++ profile members to metadata using fixed rules or OpenAI function calling."""

import json

from metadata import SLOTS
from openai_api import create_response


def choose_mapping(model, header, fields):
    if not model:
        return dict(SLOTS)

    tool_name = "map_profile_fields"
    metadata_keys = list(fields)
    properties = {slot: {"type": "string", "enum": metadata_keys} for slot in SLOTS}
    response = create_response(
        model=model,
        instructions="Match each C++ Profile member to a metadata key using map_profile_fields.",
        input=json.dumps({"cpp_header": header, "metadata_fields": metadata_keys}),
        tools=[{
            "type": "function",
            "name": tool_name,
            "description": "Associate every C++ Profile member with its source metadata key.",
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(SLOTS),
                "additionalProperties": False,
            },
            "strict": True,
        }],
        tool_choice={"type": "function", "name": tool_name},
        parallel_tool_calls=False,
    )
    calls = [item for item in response.output if item.type == "function_call"]
    if len(calls) != 1 or calls[0].name != tool_name:
        raise ValueError("Expected one map_profile_fields call from OpenAI")
    mapping = json.loads(calls[0].arguments)
    if mapping != SLOTS:
        raise ValueError("Proposed mapping disagrees with the firmware field contract")
    return mapping
