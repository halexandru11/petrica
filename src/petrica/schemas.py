"""Export the JSON Schemas of the web API for the frontend's generated Zod schemas.

Run `uv run python -m petrica.schemas` to print them. The frontend's
`pnpm api:generate` converts the output with json-schema-to-zod, which does not
resolve `$ref`, so references are inlined here.
"""

import json
from typing import Any, Literal, cast

from pydantic import TypeAdapter

from .export import Rendered
from .pipeline import Review
from .web import GenerateRequest, Problems, ReformulateRequest

Schema = dict[str, Any]
Mode = Literal["validation", "serialization"]

# Requests use the validation schema and responses the serialization schema.
API: dict[str, tuple[TypeAdapter[Any], Mode]] = {
    "ReformulateRequest": (TypeAdapter(ReformulateRequest), "validation"),
    "GenerateRequest": (TypeAdapter(GenerateRequest), "validation"),
    "Review": (TypeAdapter(Review), "serialization"),
    "Rendered": (TypeAdapter(Rendered), "serialization"),
    "Problems": (TypeAdapter(Problems), "serialization"),
}


def inline_refs(schema: Schema) -> Schema:
    """Replace every local `$ref` with a copy of its definition."""
    definitions: Schema = schema.get("$defs", {})

    def resolve(value: Any, seen: tuple[str, ...]) -> Any:
        if isinstance(value, list):
            return [resolve(item, seen) for item in cast(list[Any], value)]
        if not isinstance(value, dict):
            return value
        node = {
            key: resolve(item, seen)
            for key, item in cast(Schema, value).items()
            if key not in ("$defs", "$ref")
        }
        ref = cast(Schema, value).get("$ref")
        if ref is None:
            return node
        name = str(ref).removeprefix("#/$defs/")
        if name in seen:
            raise ValueError(f"Cannot inline the self-referencing schema {name}")
        if name not in definitions:
            raise ValueError(f"Unsupported schema reference {ref}")
        return {**resolve(definitions[name], (*seen, name)), **node}

    return resolve(schema, ())


def api_schemas() -> dict[str, Schema]:
    return {
        name: inline_refs(adapter.json_schema(mode=mode))
        for name, (adapter, mode) in API.items()
    }


if __name__ == "__main__":
    print(json.dumps(api_schemas(), indent=2))
