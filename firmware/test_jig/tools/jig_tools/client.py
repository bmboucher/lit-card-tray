"""
HTTP client of the jig. Every request is signed with HMAC-SHA256 over method, path, a nonce of the jig and the hash
of the body; every answer to a signed request must carry a valid signature of the jig.
"""

import hashlib
import hmac
import http.client
import time

import pydantic

from jig_tools import constants, models

_REQUEST_DOMAIN = "LCTJIG1"
_RESPONSE_DOMAIN = "LCTJIG1-RESPONSE"
_NONCE_HEADER = "X-Jig-Nonce"
_BODY_HASH_HEADER = "X-Jig-Body-SHA256"
_AUTH_HEADER = "X-Jig-Auth"
_RESPONSE_AUTH_HEADER = "X-Jig-Response-Auth"
_ATTEMPTS = 2


class JigError(Exception):
    """A request to the jig did not succeed."""


class Unreachable(JigError):
    """No connection, no name or no answer in time."""


class NoAnswer(Unreachable):
    """A signed request was sent, or partly sent, and no answer came: the jig may have acted on it."""


class KeyRefused(JigError):
    """The jig does not accept the key."""


class Refused(JigError):
    """The jig understood the request and refused it."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        """HTTP status of the answer."""


class FakeServer(JigError):
    """The answer is not signed by a holder of the key, or is not an answer of a jig."""


class Restarted(JigError):
    """The jig restarted while a run was awaited."""


class TimedOut(JigError):
    """The awaited run did not finish, or its report is gone."""


class _Response(pydantic.BaseModel):
    status: int
    nonce: str | None
    signature: str | None
    retry_after: str | None
    body: bytes


class _ConnectionLost(Exception):
    def __init__(self, while_sending: bool) -> None:
        super().__init__()
        self.while_sending = while_sending


class JigClient:
    """One jig. Each request uses its own connection."""

    def __init__(self, host: str, key: bytes, timeout_s: float = constants.REQUEST_TIMEOUT_S) -> None:
        self.host = host
        """Name or address of the jig, optionally with ``:port``."""
        self._key = key
        self._timeout_s = timeout_s
        self._next_nonce: str | None = None

    def status_json(self) -> bytes:
        """``GET /status`` as received."""
        return self._request("GET", "/status")

    def status(self) -> models.Status:
        """``GET /status``."""
        return models.Status.model_validate_json(self.status_json())

    def report_text(self) -> str:
        """The last report as text."""
        return self._request("GET", "/report").decode("utf-8", errors="replace")

    def report_json(self) -> bytes:
        """The last report as the JSON document received."""
        return self._request("GET", "/report.json")

    def log(self) -> str:
        """The event log."""
        return self._request("GET", "/log").decode("utf-8", errors="replace")

    def set_board(self, board: str) -> models.BoardResult:
        """Select the board."""
        return models.BoardResult.model_validate_json(self._request("PUT", "/board", board.encode("ascii")))

    def upload(self, board: str, image: bytes) -> models.UploadResult:
        """Store the image of a board."""
        return models.UploadResult.model_validate_json(self._request("PUT", f"/image/{board}", image))

    def run(self, action: str, board: str | None) -> models.RunStarted:
        """Start a run; ``board``, when given, must be the jig's selection."""
        fields = f'"action": "{action}"' + (f', "board": "{board}"' if board else "")
        try:
            answer = self._request("POST", "/run", f"{{{fields}}}".encode("ascii"))
        except NoAnswer as error:
            raise Unreachable(
                f"{error}\nThe run may have started. Check with 'jig.py status', or wait for its report with "
                "'jig.py report --wait', before starting another.") from None
        return models.RunStarted.model_validate_json(answer)

    def wait_for_run(self, number: int, boot: int | str,
                     timeout_s: float = constants.RUN_WAIT_TIMEOUT_S) -> models.Status:
        """Poll the status until run ``number`` of the power cycle ``boot`` is done."""
        deadline = time.monotonic() + timeout_s
        last_answer = time.monotonic()
        while True:
            try:
                status = self.status()
            except Unreachable:
                if time.monotonic() - last_answer > constants.UNREACHABLE_LIMIT_S:
                    raise
            else:
                last_answer = time.monotonic()
                if str(status.boot) != str(boot):
                    raise Restarted(f"the jig restarted while run {number} was awaited")
                if status.run.number == number and status.run.state == "done":
                    return status
                if status.run.number is not None and status.run.number > number:
                    raise TimedOut(f"run {status.run.number} has replaced run {number}; its report is gone")
            if time.monotonic() > deadline:
                raise TimedOut(f"run {number} did not finish within {timeout_s:.0f} s")
            time.sleep(constants.RUN_POLL_INTERVAL_S)

    def update_listing(self) -> models.UpdateListing:
        """The files of the slot that an update writes to."""
        return models.UpdateListing.model_validate_json(self._request("GET", "/update"))

    def put_file(self, path: str, content: bytes) -> None:
        """Write one program file into that slot."""
        self._request("PUT", f"/update/file/{path}", content)

    def activate(self, activation: models.Activation) -> models.ActivationResult:
        """Start the program of that slot at a restart."""
        body = activation.model_dump_json().encode("utf-8")
        return models.ActivationResult.model_validate_json(self._request("POST", "/update/activate", body))

    def restart(self) -> None:
        """Restart the Pico."""
        self._request("POST", "/restart")
        self._next_nonce = None

    ###### PRIVATE #######

    def _request(self, method: str, path: str, body: bytes = b"") -> bytes:
        body_hash = hashlib.sha256(body).hexdigest()
        for attempt in range(_ATTEMPTS):
            last = attempt == _ATTEMPTS - 1
            nonce = self._next_nonce or self._fetch_nonce()
            self._next_nonce = None
            signature = self._sign(_REQUEST_DOMAIN, method, path, nonce, body_hash)
            headers = {_NONCE_HEADER: nonce, _BODY_HASH_HEADER: body_hash, _AUTH_HEADER: signature}
            try:
                response = self._exchange(method, path, headers, body)
            except _ConnectionLost as lost:
                # A refused request is closed with its body unread. A lost answer to a POST is not repeated:
                # the jig may have acted on it.
                if not body or not (lost.while_sending or method != "POST"):
                    raise NoAnswer(f"the connection to {self.host} was lost") from None
                if last:
                    self.status_json()  # tells a refused key from a bad connection
                    raise Unreachable(f"the connection to {self.host} was lost twice while sending") from None
                continue

            if response.status == 401:
                if last:
                    raise KeyRefused(f"{self.host} refuses the key (deploy.py installs the key of this folder)")
                self._next_nonce = response.nonce
                continue
            if response.status == 503 and response.signature is None:
                message = _error_message(response.body)
                if response.retry_after is None:
                    raise KeyRefused(f"{self.host}: {message}")
                if last:
                    raise Refused(response.status, message)
                time.sleep(min(float(response.retry_after), constants.RETRY_AFTER_MAX_S))
                continue
            return self._accept(response, nonce)
        raise Unreachable(f"no usable answer from {self.host}")

    def _accept(self, response: _Response, request_nonce: str) -> bytes:
        """Check the jig's signature, keep the next nonce and turn error statuses into exceptions."""
        expected = self._sign(
            _RESPONSE_DOMAIN, request_nonce, str(response.status), hashlib.sha256(response.body).hexdigest(),
            response.nonce or "")
        if response.signature is None or not hmac.compare_digest(expected.encode(), response.signature.encode()):
            raise FakeServer(f"the answer of {self.host} is not signed with the key: do not trust it")
        self._next_nonce = response.nonce
        if response.status >= 300:
            raise Refused(response.status, _error_message(response.body))
        return response.body

    def _fetch_nonce(self) -> str:
        try:
            response = self._exchange("GET", "/status", {}, b"")
        except _ConnectionLost:
            raise Unreachable(f"the connection to {self.host} was lost") from None
        except NoAnswer as error:
            raise Unreachable(str(error)) from None  # nothing was asked of the jig yet
        if response.status == 503:
            raise KeyRefused(f"{self.host}: {_error_message(response.body)}")
        if response.status != 401 or not response.nonce:
            raise FakeServer(f"{self.host} does not answer like a test jig (status {response.status})")
        return response.nonce

    def _sign(self, *fields: str) -> str:
        message = "".join(f"{field}\n" for field in fields)
        return hmac.new(self._key, message.encode("utf-8"), hashlib.sha256).hexdigest()

    def _exchange(self, method: str, path: str, headers: dict[str, str], body: bytes) -> _Response:
        try:
            connection = http.client.HTTPConnection(self.host, timeout=self._timeout_s)
            connection.connect()
        except (OSError, ValueError, http.client.HTTPException) as error:  # ValueError: a name that cannot be encoded
            raise Unreachable(f"cannot connect to {self.host}: {error}") from None
        sent = False
        try:
            connection.request(method, path, body=body or None, headers=headers)
            sent = True
            answer = connection.getresponse()
            return _Response(
                status=answer.status, nonce=answer.getheader(_NONCE_HEADER),
                signature=answer.getheader(_RESPONSE_AUTH_HEADER), retry_after=answer.getheader("Retry-After"),
                body=answer.read())
        except TimeoutError:
            raise NoAnswer(f"{self.host} did not answer within {self._timeout_s:.0f} s") from None
        except (ConnectionError, http.client.HTTPException):
            raise _ConnectionLost(while_sending=not sent) from None
        except OSError as error:
            raise Unreachable(f"the connection to {self.host} failed: {error}") from None
        finally:
            connection.close()


def _error_message(body: bytes) -> str:
    """The ``error`` text of a JSON error answer, else the body."""
    try:
        return _ErrorDocument.model_validate_json(body).error
    except pydantic.ValidationError:
        return body.decode("utf-8", errors="replace").strip()


class _ErrorDocument(pydantic.BaseModel):
    error: str
