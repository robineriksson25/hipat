import ast
import re
import xml.etree.ElementTree as ET

ADD_ATTR_RE = re.compile(r"^add attr (?P<name>'.*?') to (?P<path>\S+) with value (?P<value>.+)$")
REMOVE_ATTR_RE = re.compile(r"^remove attr (?P<name>'.*?') of (?P<path>\S+)$")
CHANGE_ATTR_RE = re.compile(r"^change attr (?P<name>'.*?') of (?P<path>\S+) to (?P<value>.+)$")
CHANGE_TEXT_RE = re.compile(r"^change text of (?P<path>\S+) to (?P<value>.+)$")
REMOVE_CHILD_RE = re.compile(r"^remove child (?P<child>\S+) at (?P<path>\S+)$")
ADD_CHILD_RE = re.compile(r"^add child (?P<child>\S+) at (?P<path>\S+)$")
SEGMENT_RE = re.compile(r"^(?P<tag>[^\[\]/]+)(?:\[(?P<idx>\d+)\])?$")


class XmlPatchError(ValueError):
    """Raised when a patch instruction cannot be applied to the target XML."""
    pass


def _literal(text: str):
    return ast.literal_eval(text)


def _split_instructions(diff_text: str) -> list[str]:
    """Split a comma-separated diff into instructions, ignoring commas inside quoted literals."""
    instructions: list[str] = []
    current: list[str] = []
    quote: str | None = None
    escaped = False

    for ch in diff_text:
        current.append(ch)
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if quote is not None:
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == ",":
            current.pop()
            instructions.append("".join(current))
            current = []

    if current:
        instructions.append("".join(current))
    return instructions


def _navigate(root: ET.Element, path: str) -> ET.Element | None:
    """Resolve a slash-delimited path (with optional [i] indices) to an element, or None if missing."""
    segments = []
    for part in path.split("/"):
        match = SEGMENT_RE.match(part)
        if not match:
            raise XmlPatchError(f"Invalid path segment '{part}' in '{path}'.")
        idx = int(match.group("idx")) if match.group("idx") is not None else 0
        segments.append((match.group("tag"), idx))

    root_tag, _ = segments[0]
    if root.tag != root_tag:
        raise XmlPatchError(
            f"Root mismatch in diff path. Expected '{root.tag}', got '{root_tag}'."
        )

    element = root
    for tag, idx in segments[1:]:
        candidates = [child for child in element if child.tag == tag]
        if idx >= len(candidates):
            return None
        element = candidates[idx]
    return element


def _remove_last_child_with_tag(parent: ET.Element, child_tag: str) -> None:
    for child in reversed(list(parent)):
        if child.tag == child_tag:
            parent.remove(child)
            return
    raise XmlPatchError(f"No child '{child_tag}' found under '{parent.tag}' for removal.")


def patch_xml_from_diff(diff_text: str, xml_bytes: bytes) -> str:
    """Apply output from xml_differ.xml_diff to xml_bytes and return patched XML as string."""
    root = ET.fromstring(xml_bytes.decode("utf-8"))

    for raw_instruction in _split_instructions(diff_text):
        instruction = raw_instruction.strip()
        if not instruction:
            continue

        match = ADD_ATTR_RE.match(instruction)
        if match:
            target = _navigate(root, match.group("path"))
            if target is None:
                continue
            target.set(_literal(match.group("name")), _literal(match.group("value")))
            continue

        match = REMOVE_ATTR_RE.match(instruction)
        if match:
            target = _navigate(root, match.group("path"))
            if target is None:
                continue
            target.attrib.pop(_literal(match.group("name")), None)
            continue

        match = CHANGE_ATTR_RE.match(instruction)
        if match:
            target = _navigate(root, match.group("path"))
            if target is None:
                continue
            target.set(_literal(match.group("name")), _literal(match.group("value")))
            continue

        match = CHANGE_TEXT_RE.match(instruction)
        if match:
            target = _navigate(root, match.group("path"))
            if target is None:
                continue
            target.text = _literal(match.group("value"))
            continue

        match = REMOVE_CHILD_RE.match(instruction)
        if match:
            parent = _navigate(root, match.group("path"))
            if parent is None:
                continue
            _remove_last_child_with_tag(parent, match.group("child"))
            continue

        match = ADD_CHILD_RE.match(instruction)
        if match:
            parent = _navigate(root, match.group("path"))
            if parent is None:
                continue
            parent.append(ET.Element(match.group("child")))
            continue

        raise XmlPatchError(f"Unknown instruction: '{instruction}'")

    return ET.tostring(root, encoding="unicode")