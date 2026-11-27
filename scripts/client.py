"""HTTP client used by the repeatable experiments and developer checks."""
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def call(base, path, choice=None, key=None, timeout=8):
    content = None if choice is None else json.dumps({"choice": choice}).encode()
    headers = {"Content-Type": "application/json"}
    if key is not None:
        headers["Idempotency-Key"] = key
    request = Request(base + path, data=content, headers=headers)
    try:
        response = urlopen(request, timeout=timeout)
    except HTTPError as response_error:
        with response_error as error:
            return error.code, json.load(error)
    with response:
        return response.status, json.load(response)
