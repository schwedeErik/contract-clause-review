"""Starts the Docker image with the limits of the free host and uses the app like a browser.

`python -m scripts.check_image IMAGE` fails if the image runs as root, does not answer or needs
more memory than the host has. It prints the start time, what is sent and the highest memory use.
"""

import argparse
import json
import re
import subprocess
import time
import urllib.request
from collections.abc import Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from typing import Any

from clause_review.ui.answer_list import ANSWER_LIST_ID
from clause_review.ui.app import HEALTH_PATH
from clause_review.ui.layout import SHOWN_CONTRACT_ID, VIEWER_ID
from scripts.callback_request import callback_request

MEMORY_LIMIT_MB = 512
CPUS = 0.1
# Not the port in the Dockerfile, so the check also shows that the server follows PORT.
CONTAINER_PORT = 10000
START_TIMEOUT_SECONDS = 120
# Enough to show what a second answer sends. All of them would only take time.
SECOND_ANSWERS = 10


def main() -> None:
    """Start a container from the image, check it and remove it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--port", type=int, default=8053, help="a free port on this computer")
    arguments = parser.parse_args()

    container = docker(
        "run",
        "--detach",
        f"--memory={MEMORY_LIMIT_MB}m",
        # The same number again means no swap, so the limit is a real one.
        f"--memory-swap={MEMORY_LIMIT_MB}m",
        f"--cpus={CPUS}",
        f"--env=PORT={CONTAINER_PORT}",
        f"--publish=127.0.0.1:{arguments.port}:{CONTAINER_PORT}",
        arguments.image,
    )
    try:
        check(container, f"http://127.0.0.1:{arguments.port}")
    except Exception:
        print(docker("logs", container))
        raise
    finally:
        docker("rm", "--force", container)


def check(container: str, url: str) -> None:
    """Use the app in a running container and print what it needed."""
    print(f"Healthy after {wait_until_healthy(container, url):.0f} s with {CPUS} CPU")

    files = load_page(url)
    print(f"Page loaded with {files} files")

    layout = fetch(f"{url}/_dash-layout")
    rows = list(answer_rows(json.loads(layout)))
    if not rows:
        raise RuntimeError("The page lists no answers.")
    print(f"{len(rows)} answers listed in {len(layout) / 1000:.0f} kB")
    open_every_contract(url, rows)

    user = docker("exec", container, "id", "-u")
    if user == "0":
        raise RuntimeError("The server runs as root.")
    peak = int(docker("exec", container, "cat", "/sys/fs/cgroup/memory.peak")) / 1024**2
    print(f"Highest memory use: {peak:.0f} MB of {MEMORY_LIMIT_MB} MB")
    if docker("inspect", "--format={{.State.OOMKilled}}", container) != "false":
        raise RuntimeError("A process was stopped because the memory was full.")


def wait_until_healthy(container: str, url: str) -> float:
    """Return the seconds until the health path answered."""
    start = time.monotonic()
    while time.monotonic() - start < START_TIMEOUT_SECONDS:
        if docker("inspect", "--format={{.State.Running}}", container) != "true":
            raise RuntimeError("The container stopped.")
        try:
            fetch(url + HEALTH_PATH)
        except OSError:  # Not listening yet.
            time.sleep(0.5)
        else:
            return time.monotonic() - start
    raise TimeoutError(f"No answer from {HEALTH_PATH} after {START_TIMEOUT_SECONDS} s.")


def load_page(url: str) -> int:
    """Load the page with its scripts and styles, several at once, and return their number."""
    page = fetch(url).decode()
    paths = re.findall(r'(?:src|href)="(/[^"]+)"', page)
    if not paths:
        raise RuntimeError("The page loads no files.")
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda path: fetch(url + path), [*paths, "/_dash-dependencies"]))
    return len(paths)


def answer_rows(component: Any) -> Iterator[dict[str, Any]]:
    """Find the rows of the answer list in the page's component tree."""
    if isinstance(component, list):
        for child in component:
            yield from answer_rows(child)
    elif isinstance(component, dict):
        properties = component["props"]
        if properties.get("id") == ANSWER_LIST_ID:
            yield from properties["rowData"]
        yield from answer_rows(properties.get("children"))


def open_every_contract(url: str, rows: list[dict[str, Any]]) -> None:
    """Open every contract, go on to a second answer in some, and print what that sends."""
    callbacks = json.loads(fetch(f"{url}/_dash-dependencies"))
    by_contract: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_contract.setdefault(row["contract_id"], []).append(row)

    first: list[int] = []
    second: list[int] = []
    seconds: list[float] = []
    for contract_id, (row, *others) in by_contract.items():
        start = time.monotonic()
        first.append(select(url, callbacks, row, shown_contract=None))
        seconds.append(time.monotonic() - start)
        if others and len(second) < SECOND_ANSWERS:
            second.append(select(url, callbacks, others[0], shown_contract=contract_id))
    print(
        f"{len(first)} contracts opened, median {median(first) / 1000:.0f} kB in "
        f"{median(seconds):.1f} s, largest {max(first) / 1000:.0f} kB, slowest {max(seconds):.1f} s"
    )
    if second:
        print(f"Next answer in the same contract: at most {max(second) / 1000:.1f} kB")


def select(
    url: str, callbacks: list[dict[str, Any]], row: dict[str, Any], shown_contract: str | None
) -> int:
    """Send the request that the browser sends when a row is selected. Return the answer's size.

    `shown_contract` is the contract that the page already has, whose text must not come again.
    """
    values: Mapping[str, Any] = {
        f"{ANSWER_LIST_ID}.selectedRows": [row],
        f"{SHOWN_CONTRACT_ID}.data": shown_contract,
    }
    body = callback_request(callbacks, f"{VIEWER_ID}.text", values)
    answer = fetch(f"{url}/_dash-update-component", json.dumps(body).encode())
    viewer = json.loads(answer)["response"][VIEWER_ID]
    if viewer["label"] != f"Text of {row['contract']}":
        raise RuntimeError(f"Selecting {row['answer_id']} did not show it.")
    # A contract that cannot be loaded comes as an empty text.
    if bool(viewer.get("text")) == (shown_contract == row["contract_id"]):
        raise RuntimeError(f"{row['answer_id']}: the contract text is missing or came twice.")
    return len(answer)


def fetch(url: str, body: bytes | None = None) -> bytes:
    """Return the content behind a URL. An error status is an `OSError`."""
    request = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        content: bytes = response.read()
    return content


def docker(*arguments: str) -> str:
    """Run a Docker command and return what it printed."""
    result = subprocess.run(
        ["docker", *arguments],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT if arguments[0] == "logs" else None,
    )
    return result.stdout.strip()


if __name__ == "__main__":
    main()
