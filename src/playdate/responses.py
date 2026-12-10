import json
from typing import Any

from playdate.types import Response


def json_response(status: int, body: Any = None) -> Response:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": "" if body is None else json.dumps(body),
    }


def error(status: int, message: str) -> Response:
    return json_response(status, {"message": message})
