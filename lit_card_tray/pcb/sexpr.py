"""
Minimal S-expression reader for KiCad files.

KiCad stores symbols, footprints, schematics and boards as S-expressions. The
generator only needs to read them (to take pin positions from library symbols,
to cut single symbols out of a library, and to check generated files), so this
module provides a small typed parser. Atoms and quoted strings both become
plain ``str`` values; a list is a ``list[SExpr]`` whose first element is
normally the tag.
"""

import pathlib

type SExpr = str | list[SExpr]
"""A parsed S-expression: an atom or string, or a list of expressions."""

_OPEN: str = "("
_CLOSE: str = ")"
_QUOTE: str = '"'
_ESCAPE: str = "\\"
_NEWLINE: str = "\n"
_NEWLINE_ESCAPE: str = "n"


def parse(text: str) -> list[SExpr]:
    """Parse text holding exactly one top-level S-expression list."""
    tokens = _tokenize(text)
    root, end = _read_list(tokens, 0)
    if end != len(tokens):
        raise ValueError("text holds more than one top-level S-expression")
    return root


def parse_file(path: pathlib.Path) -> list[SExpr]:
    """Parse a KiCad file."""
    return parse(path.read_text(encoding="utf-8"))


def children(node: list[SExpr], tag: str) -> list[list[SExpr]]:
    """All direct child lists of ``node`` whose first element is ``tag``."""
    return [item for item in node if isinstance(item, list) and item and item[0] == tag]


def child(node: list[SExpr], tag: str) -> list[SExpr] | None:
    """The first direct child list with the given tag, or None."""
    found = children(node, tag)
    return found[0] if found else None


def atom(node: list[SExpr], index: int) -> str:
    """The element at ``index`` of a list, which must be an atom or string."""
    value = node[index]
    if not isinstance(value, str):
        raise ValueError(f"expected an atom at index {index} of {node[:2]}")
    return value


def extract_block(text: str, opening: str) -> str:
    """Return the balanced parenthesised block of ``text`` that starts with the exact string ``opening``."""
    start = text.index(opening)
    depth = 0
    in_string = False
    index = start
    while index < len(text):
        char = text[index]
        if in_string:
            if char == _ESCAPE:
                index += 1
            elif char == _QUOTE:
                in_string = False
        elif char == _QUOTE:
            in_string = True
        elif char == _OPEN:
            depth += 1
        elif char == _CLOSE:
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
        index += 1
    raise ValueError(f"unbalanced block starting with {opening!r}")


def quote(text: str) -> str:
    """Quote a string for output."""
    escaped = text.replace(_ESCAPE, _ESCAPE * 2).replace(_QUOTE, _ESCAPE + _QUOTE).replace("\n", _ESCAPE + "n")
    return f'"{escaped}"'


###### PRIVATE ######


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char in (_OPEN, _CLOSE):
            tokens.append(char)
            index += 1
        elif char == _QUOTE:
            index, value = _read_string(text, index)
            tokens.append(_QUOTE + value)
        elif char.isspace():
            index += 1
        else:
            end = index
            while end < len(text) and not text[end].isspace() and text[end] not in (_OPEN, _CLOSE):
                end += 1
            tokens.append(text[index:end])
            index = end
    return tokens


def _read_string(text: str, start: int) -> tuple[int, str]:
    characters: list[str] = []
    index = start + 1
    while text[index] != _QUOTE:
        if text[index] == _ESCAPE:
            index += 1
            characters.append(_NEWLINE if text[index] == _NEWLINE_ESCAPE else text[index])
        else:
            characters.append(text[index])
        index += 1
    return index + 1, "".join(characters)


def _read_list(tokens: list[str], start: int) -> tuple[list[SExpr], int]:
    if tokens[start] != _OPEN:
        raise ValueError("expected an opening parenthesis")
    items: list[SExpr] = []
    index = start + 1
    while tokens[index] != _CLOSE:
        token = tokens[index]
        if token == _OPEN:
            nested, index = _read_list(tokens, index)
            items.append(nested)
        else:
            items.append(token[1:] if token.startswith(_QUOTE) else token)
            index += 1
    return items, index + 1
