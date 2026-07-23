import ast
import re
import xml.etree.ElementTree as ET
from collections import defaultdict, deque
IN_CONTEXT_RE = re.compile(r"^in (?P<tag>[^:]+):$")
ADD_ATTR_RE = re.compile(r"^add attr (?P<name>'.*?') to (?P<tag>\S+) with value (?P<value>.+)$")
REMOVE_ATTR_RE = re.compile(r"^remove attr (?P<name>'.*?') of (?P<tag>\S+)$")
CHANGE_ATTR_RE = re.compile(r"^change attr (?P<name>'.*?') of (?P<tag>\S+) to (?P<value>.+)$")
CHANGE_TEXT_RE = re.compile(r"^change text of (?P<tag>\S+) to (?P<value>.+)$")
REMOVE_CHILD_RE = re.compile(r"^remove child (?P<child>\S+) at (?P<parent>\S+)$")
ADD_CHILD_RE = re.compile(r"^add child (?P<child>\S+) at (?P<parent>\S+)$")


class XmlPatchError(ValueError):
    """Raised when a patch instruction cannot be applied to the target XML."""
    pass


def _tab_depth(line: str) -> int:
    return len(line) - len(line.lstrip("\t"))


def _literal(text: str):
    return ast.literal_eval(text)


def _ensure_tag(element: ET.Element, expected_tag: str, instruction: str) -> None:
    if element.tag != expected_tag:
        raise XmlPatchError(
            f"Instruction '{instruction}' targets tag '{expected_tag}', but current context is '{element.tag}'."
        )


def _remove_last_child_with_tag(parent: ET.Element, child_tag: str) -> None:
    for child in reversed(list(parent)):
        if child.tag == child_tag:
            parent.remove(child)
            return
    raise XmlPatchError(f"No child '{child_tag}' found under '{parent.tag}' for removal.")


def _resolve_context_child(
    parent: ET.Element,
    child_tag: str,
    pending_added: dict[int, dict[str, deque[ET.Element]]],
    pending_added_ids: set[int],
    seen_existing: dict[int, dict[str, int]],
) -> ET.Element:
    parent_id = id(parent)

    queued = pending_added[parent_id][child_tag]
    if queued:
        elem = queued.popleft()
        pending_added_ids.discard(id(elem))
        return elem

    idx = seen_existing[parent_id][child_tag]
    candidates = [
        child
        for child in list(parent)
        if child.tag == child_tag and id(child) not in pending_added_ids
    ]

    if idx >= len(candidates):
        return None

    elem = candidates[idx]
    seen_existing[parent_id][child_tag] += 1
    return elem


def patch_xml_from_diff(diff_text: str, xml_bytes: bytes) -> str:
    """Apply output from xml_differ.xml_diff to xml_bytes and return patched XML as string."""
    root = ET.fromstring(xml_bytes.decode("utf-8"))

    contexts: dict[int, ET.Element] = {}
    pending_added: dict[int, dict[str, deque[ET.Element]]] = defaultdict(lambda: defaultdict(deque))
    pending_added_ids: set[int] = set()
    seen_existing: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    skip_below_depth: int | None = None

    for raw_line in diff_text.splitlines():
        if not raw_line.strip():
            continue

        depth = _tab_depth(raw_line)
        instruction = raw_line.strip()

        if skip_below_depth is not None:
            if depth >= skip_below_depth:
                continue
            else:
                skip_below_depth = None

        in_match = IN_CONTEXT_RE.match(instruction)
        if in_match:
            tag = in_match.group("tag")
            if depth == 0:
                if root.tag != tag:
                    raise XmlPatchError(
                        f"Root mismatch in diff context. Expected '{root.tag}', got '{tag}'."
                    )
                contexts[depth] = root
            else:
                parent = contexts.get(depth - 1)
                if parent is None:
                    skip_below_depth = depth
                    continue
                resolved = _resolve_context_child(
                    parent,
                    tag,
                    pending_added,
                    pending_added_ids,
                    seen_existing,
                )
                if resolved is None:
                    skip_below_depth = depth
                    continue
                contexts[depth] = resolved
            continue

        context = contexts.get(depth - 1)
        if context is None:
            continue

        match = ADD_ATTR_RE.match(instruction)
        if match:
            _ensure_tag(context, match.group("tag"), instruction)
            context.set(_literal(match.group("name")), _literal(match.group("value")))
            continue

        match = REMOVE_ATTR_RE.match(instruction)
        if match:
            _ensure_tag(context, match.group("tag"), instruction)
            context.attrib.pop(_literal(match.group("name")), None)
            continue

        match = CHANGE_ATTR_RE.match(instruction)
        if match:
            _ensure_tag(context, match.group("tag"), instruction)
            context.set(_literal(match.group("name")), _literal(match.group("value")))
            continue

        match = CHANGE_TEXT_RE.match(instruction)
        if match:
            _ensure_tag(context, match.group("tag"), instruction)
            context.text = _literal(match.group("value"))
            continue

        match = REMOVE_CHILD_RE.match(instruction)
        if match:
            _ensure_tag(context, match.group("parent"), instruction)
            _remove_last_child_with_tag(context, match.group("child"))
            continue

        match = ADD_CHILD_RE.match(instruction)
        if match:
            _ensure_tag(context, match.group("parent"), instruction)
            child = ET.Element(match.group("child"))
            context.append(child)
            pending_added[id(context)][match.group("child")].append(child)
            pending_added_ids.add(id(child))
            continue

        raise XmlPatchError(f"Unknown instruction: '{instruction}'")

    return ET.tostring(root, encoding="unicode")