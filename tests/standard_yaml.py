"""Read ``archive_standard.yaml`` without a YAML dependency.

The project has none, and the tools that read the standard run on a bare
interpreter. This is a strict reader for the subset that file uses: nested
mappings by indentation, block lists of scalars, flow lists, and single- or
double-quoted scalars with trailing comments. A flow mapping (``{a: b}``) is
returned as its raw text. Anything else raises, so a new construct in the file
is noticed here rather than silently misread.
"""

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
STANDARD_YAML = REPO_ROOT / "archive_standard.yaml"

_KEY_RE = re.compile(r'^(?P<key>"[^"]+"|[A-Za-z_][A-Za-z0-9_]*):(?:\s+(?P<value>.*))?$')


def _strip_comment(text: str) -> str:
    """``text`` up to a ``#`` that starts a comment (outside any quotes)."""
    quote = None
    for index, char in enumerate(text):
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char == "#" and (index == 0 or text[index - 1].isspace()):
            return text[:index].rstrip()
    return text.rstrip()


def _scalar(text: str):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")            # YAML single quotes: no escapes
    if len(text) >= 2 and text[0] == text[-1] == '"':
        try:
            return json.loads(text)
        except ValueError:
            return text[1:-1]
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def _flow_list(text: str) -> list:
    items, current, quote = [], "", None
    for char in text[1:-1]:
        if quote:
            current += char
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
            current += char
        elif char == ",":
            items.append(current)
            current = ""
        else:
            current += char
    if current.strip():
        items.append(current)
    return [_scalar(item) for item in items]


def _value(text: str):
    text = _strip_comment(text)
    if text.startswith("[") and text.endswith("]"):
        return _flow_list(text)
    if text.startswith("{"):
        return text                                      # flow mapping: raw
    return _scalar(text)


def load(path: Path = STANDARD_YAML) -> dict:
    root: dict = {}
    # (indent, container) -- the mapping or list lines at that indent belong to.
    stack: list[tuple[int, object]] = [(-1, root)]
    pending = None                                       # (indent, parent, key) awaiting children
    for number, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()

        if pending is not None:
            pending_indent, parent, key = pending
            if indent > pending_indent:
                container = [] if line.startswith("- ") else {}
                parent[key] = container
                stack.append((indent, container))
            pending = None
        while stack[-1][0] > indent:
            stack.pop()
        container = stack[-1][1]

        if line.startswith("- "):
            if not isinstance(container, list):
                raise ValueError("line %d: list item outside a list" % number)
            container.append(_value(line[2:]))
            continue
        match = _KEY_RE.match(line)
        if match is None or not isinstance(container, dict):
            raise ValueError("line %d: cannot read %r" % (number, raw))
        key = _scalar(match.group("key"))
        value = match.group("value")
        if value is None or not _strip_comment(value):
            container[key] = None
            pending = (indent, container, key)
        else:
            container[key] = _value(value)
    return root
