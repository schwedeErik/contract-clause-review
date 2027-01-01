"""Builds the requests that the browser sends to a Dash app."""

from collections.abc import Iterable, Mapping
from typing import Any


def callback_request(
    callbacks: Iterable[dict[str, Any]], output: str, values: Mapping[str, Any]
) -> dict[str, Any]:
    """Return the body for `/_dash-update-component`.

    `callbacks` is what `/_dash-dependencies` returns. `output` names one of the outputs of the
    callback and `values` gives its inputs and states, all written as `id.property`.

    Raises:
        StopIteration: If no callback has this output.
        KeyError: If a value is missing.
    """
    callback, outputs = next(
        (callback, outputs)
        for callback in callbacks
        if output in (outputs := _output_names(callback["output"]))
    )

    def with_values(parts: list[dict[str, str]]) -> list[dict[str, Any]]:
        return [{**part, "value": values[f"{part['id']}.{part['property']}"]} for part in parts]

    targets = [dict(zip(("id", "property"), name.split("."), strict=True)) for name in outputs]
    return {
        "output": callback["output"],
        "outputs": targets if callback["output"].startswith("..") else targets[0],
        "inputs": with_values(callback["inputs"]),
        "state": with_values(callback["state"]),
        "changedPropIds": [f"{part['id']}.{part['property']}" for part in callback["inputs"]],
    }


def _output_names(output: str) -> list[str]:
    """Split the name of a callback. Dash writes several outputs as `..a.b...c.d..`."""
    return output.strip(".").split("...")
