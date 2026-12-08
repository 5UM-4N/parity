import json

from fastapi.responses import JSONResponse


class ExpressJSON(JSONResponse):
    # express res.json() always sends charset
    media_type = "application/json; charset=utf-8"

    def render(self, content) -> bytes:
        return json.dumps(content, ensure_ascii=False, separators=(",", ":")).encode()


class HttpError(Exception):
    def __init__(self, status: int, body):
        self.status = status
        self.body = body


class Unauthorized(Exception):
    pass


def validation(field: str, message: str) -> HttpError:
    return HttpError(422, {"errors": {field: [message]}})
