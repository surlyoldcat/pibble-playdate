import json


def json_response(status, body=None):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": "" if body is None else json.dumps(body),
    }


def error(status, message):
    return json_response(status, {"message": message})
