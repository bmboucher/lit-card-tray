# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""
MicroPython side of tests/test_jig_micropython.py: runs in the MicroPython interpreter, in a folder laid out like the
Pico. It executes the code that the host sends, with ``rpc`` calls back to the host's simulator. One message is
"<length>\n<json>" from the host, and a line starting with 0x01 to the host; other output is what the device printed.
"""

import builtins
import io
import json
import os
import sys

import fakes
import codec

_stdin = sys.stdin
_stdout = sys.stdout


def _send(message):
    _stdout.write("\x01" + json.dumps(message) + "\n")


def _receive():
    line = _stdin.readline()
    if not line:
        raise SystemExit
    size = int(line)
    text = ""
    while len(text) < size:
        text += _stdin.read(size - len(text))
    return json.loads(text)


def rpc(target, method, *args):
    """Call a method of an object of the host."""
    _send({"rpc": target, "method": method, "args": [codec.encode(value) for value in args]})
    reply = _receive()
    codec.CLOCK[:] = reply.get("clock", [])
    for key, content in reply.get("memory", []):
        codec.TARGETS[key][:] = codec.decode(content)
    if "raise" in reply:
        codec.throw(reply["raise"])
    return codec.decode(reply["value"])


def _serve():
    codec.rpc = rpc
    fakes.install()
    sys.path.insert(0, "app_a")
    namespace = {"__name__": "device", "rpc": rpc, "fakes": fakes, "codec": codec}
    while True:
        command = _receive()
        codec.CLOCK[:] = []
        namespace["args"] = codec.decode(command["args"])
        namespace["result"] = None
        try:
            exec(command["code"], namespace)
            _send({"done": codec.encode(namespace["result"])})
        except BaseException as error:
            trace = io.StringIO()
            sys.print_exception(error, trace)
            _send({"error": trace.getvalue()})


_serve()
