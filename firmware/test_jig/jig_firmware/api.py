"""
The routes of the HTTP server and their handlers, which call methods of the app. Authentication, body limits and body
hashes are the server's business: a handler only sees requests that passed them.
"""

import json

from jig_firmware import boards, image, limits, storage, update

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc

    from jig_firmware import app as app_module  # pyright: ignore[reportMissingModuleSource]

    # Method, path, is_prefix, body limit, allowed during a run, handler.
    Route = tuple[str, str, bool, int, bool, collections.abc.Callable[["app_module.App", "Request"], "Response"]]

JSON_TYPE = "application/json"
"""Content type of most answers."""
TEXT_TYPE = "text/plain; charset=utf-8"
"""Content type of the text report, the log and the 401 answer."""
ACTIONS = ("both", "program", "test")
"""What a run can do."""

_UPDATE_FILE_PREFIX = "/update/file/"


class Request:
    """A request that passed authentication, with its body."""

    def __init__(self, method: str, path: str, headers: "dict[str, str]", body: "bytes | memoryview") -> None:
        self.method = method
        """HTTP method."""
        self.path = path
        """Request target."""
        self.headers = headers
        """Header values by lower-case name."""
        self.body = body
        """The body; a view of the shared buffer, valid until the next request or run."""


class Response:
    """An answer. ``pieces`` is called twice (for length and hash, then to send) and must yield the same both times."""

    def __init__(self, status: int, pieces: "collections.abc.Callable[[], collections.abc.Iterable[str | bytes]]",
                 content_type: str = JSON_TYPE, headers: "tuple[tuple[str, str], ...]" = ()) -> None:
        self.status = status
        """HTTP status."""
        self.pieces = pieces
        """Yields the body as str or bytes."""
        self.content_type = content_type
        """Value of Content-Type."""
        self.headers = headers
        """Further (name, value) pairs."""


def json_response(status: int, document: object, headers: "tuple[tuple[str, str], ...]" = ()) -> Response:
    """A JSON answer."""
    text = json.dumps(document)
    return Response(status, lambda: (text,), headers=headers)


def error_response(status: int, message: str, headers: "tuple[tuple[str, str], ...]" = ()) -> Response:
    """``{"error": message}``."""
    return json_response(status, {"error": message}, headers)


def find(method: str, path: str) -> "tuple[Route | None, int]":
    """(route, 200) for a known method and path, else (None, 404 or 405)."""
    status = 404
    for route in ROUTES:
        route_method, route_path, is_prefix = route[:3]
        if path == route_path or (is_prefix and path.startswith(route_path)):
            if method == route_method:
                return route, 200
            status = 405
    return None, status


def dispatch(app: "app_module.App", request: Request) -> Response:
    """Run the handler of a request."""
    route, status = find(request.method, request.path)
    if route is None:
        return error_response(status, "no such route")
    return route[5](app, request)


###### PRIVATE #######

def _status(app: "app_module.App", request: Request) -> Response:
    return json_response(200, app.status())


def _report_text(app: "app_module.App", request: Request) -> Response:
    report = app.report
    if report is None:
        return error_response(404, app.no_run_message())
    return Response(200, report.text_pieces, TEXT_TYPE)


def _report_json(app: "app_module.App", request: Request) -> Response:
    report = app.report
    if report is None:
        return error_response(404, app.no_run_message())
    now_ms = app.uptime_ms()
    return Response(200, lambda: report.json_pieces(now_ms))


def _log(app: "app_module.App", request: Request) -> Response:
    lines = app.log.pieces()
    return Response(200, lambda: lines, TEXT_TYPE)


def _put_board(app: "app_module.App", request: Request) -> Response:
    board = _text_of(request.body).strip()
    if board not in boards.KINDS:
        return error_response(400, "the body must be driver or controller")
    try:
        changed = app.select_board(board)
    except storage.StorageError as error:
        return error_response(507, str(error))
    return json_response(200, {"board": board, "changed": changed})


def _put_image(app: "app_module.App", request: Request) -> Response:
    board = request.path.rsplit("/", 1)[1]
    try:
        result = app.store_image(board, request.body)
    except image.ImageError as error:
        return error_response(422, str(error))
    except storage.StorageError as error:
        return error_response(507, str(error))
    return json_response(200, result)


def _post_run(app: "app_module.App", request: Request) -> Response:
    try:
        wanted = json.loads(_text_of(request.body))
        action = wanted["action"]
        board = wanted.get("board")
    except (ValueError, KeyError, TypeError, AttributeError):
        action = board = None
    if action not in ACTIONS:
        return error_response(400, 'the body must be {"action": "both", "program" or "test", "board": optional}')
    started, reason = app.request_run(action, "http", board)
    if started is None:
        return error_response(409, reason)
    return json_response(202, started)


def _restart(app: "app_module.App", request: Request) -> Response:
    app.schedule_restart()
    return json_response(200, {"restart": True})


def _update_listing(app: "app_module.App", request: Request) -> Response:
    return json_response(200, app.update_listing())


def _put_update_file(app: "app_module.App", request: Request) -> Response:
    path = request.path[len(_UPDATE_FILE_PREFIX):]
    problem = update.path_problem(path)
    if problem:
        return error_response(400, problem)
    refusal = app.update_refusal()
    if refusal:
        return error_response(409, refusal)
    try:
        written = app.put_update_file(path, request.body)
    except storage.StorageError as error:
        return error_response(507, str(error))
    return json_response(200, {"path": path, "written": written})


def _activate(app: "app_module.App", request: Request) -> Response:
    try:
        wanted = json.loads(_text_of(request.body))
        program_id = str(wanted["id"])
        files = {str(path): str(digest) for path, digest in wanted["files"].items()}
    except (ValueError, KeyError, TypeError, AttributeError):
        return error_response(400, 'the body must be {"id": ..., "files": {path: sha256}}')
    refusal = app.update_refusal()
    if refusal:
        return error_response(409, refusal)
    try:
        result = app.activate_update(files, program_id)
    except update.UpdateError as error:
        return error_response(422, str(error))
    except storage.StorageError as error:
        return error_response(507, str(error))
    return json_response(200, {"result": result})


def _text_of(body: "bytes | memoryview") -> str:
    try:
        return bytes(body).decode()
    except UnicodeError:
        return ""


ROUTES: "tuple[Route, ...]" = (
    # method, path, is_prefix, body_limit, allowed_during_run, handler
    ("GET", "/status", False, 0, True, _status),
    ("GET", "/report", False, 0, True, _report_text),
    ("GET", "/report.json", False, 0, True, _report_json),
    ("GET", "/log", False, 0, True, _log),
    ("PUT", "/board", False, 16, False, _put_board),
    ("PUT", "/image/driver", False, image.MAX_SIZE, False, _put_image),
    ("PUT", "/image/controller", False, image.MAX_SIZE, False, _put_image),
    ("POST", "/run", False, 128, False, _post_run),
    ("POST", "/restart", False, 0, False, _restart),
    ("GET", "/update", False, 0, True, _update_listing),
    ("PUT", _UPDATE_FILE_PREFIX, True, limits.UPDATE_FILE_MAX_BYTES, False, _put_update_file),
    ("POST", "/update/activate", False, limits.UPDATE_ACTIVATE_MAX_BYTES, False, _activate),
)
"""Every route: method, path, whether the path is a prefix, body limit, allowed during a run, handler."""
