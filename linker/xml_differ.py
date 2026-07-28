import xml.etree.ElementTree as ET
from collections import defaultdict
from operator import attrgetter

def get_buckets(root):
    """Group child elements by tag name."""
    buckets = defaultdict(list)
    for child in root:
        buckets[child.tag].append(child)
    return buckets

def bin_diff(left: dict, right: dict, invert: bool = False):
    """Find elements in right that have no counterpart in left (extras by tag count)."""
    if invert:
        left, right = right, left

    left_buckets = get_buckets(left)
    right_buckets = get_buckets(right)
    
    diff = []
    for name, right_children in right_buckets.items():
        left_children = left_buckets[name]
        extra = len(right_children) - len(left_children)

        if extra > 0:
            diff.extend(right_children[-extra:])

    return diff

def pair_common(left, right):
    """Pair up elements common to both sides (excluding added/removed) by tag."""
    sort_by_tag = lambda x: sorted(x, key=attrgetter('tag'))

    diff_remove = bin_diff(left, right, invert = True)
    diff_add = bin_diff(left, right)

    left_common = filter(lambda child: child not in diff_remove, left)
    right_common = filter(lambda child: child not in diff_add, right)
    
    left_common = sort_by_tag(left_common)
    right_common = sort_by_tag(right_common)

    return zip(left_common, right_common)
 
def get_attr_add(l_attr, r_attr):
    return {attr_name: r_attr[attr_name] for attr_name in r_attr if attr_name not in l_attr}  

def get_attr_remove(l_attr, r_attr):
    return [attr_name for attr_name in l_attr if attr_name not in r_attr]

def get_attr_change(l_attr, r_attr):
    return {attr_name: r_attr[attr_name] for attr_name in r_attr if attr_name in l_attr and l_attr[attr_name] != r_attr[attr_name]}

def get_text_change(left, right):
    l_text = (left.text or "").strip()
    r_text = (right.text or "").strip()

    if l_text != r_text:
        return r_text
    return None

def child_segment(parent, child):
    """Return the path segment for child, adding a [i] index only when the tag is not unique."""
    same_tag = [c for c in parent if c.tag == child.tag]
    if len(same_tag) <= 1:
        return child.tag
    return f'{child.tag}[{same_tag.index(child)}]'

def tree_diff(left, right, path = None):
    """Recursively generate diff instructions, emitting a line only for actual changes.

    Each instruction references the element by its full slash-delimited path.
    """
    if path is None:
        path = left.tag

    l_attr, r_attr = left.attrib, right.attrib

    for name, value in get_attr_add(l_attr, r_attr).items():
        yield f'add attr {name!r} to {path} with value {value!r}'

    for name in get_attr_remove(l_attr, r_attr):
        yield f'remove attr {name!r} of {path}'

    for name, value in get_attr_change(l_attr, r_attr).items():
        yield f'change attr {name!r} of {path} to {value!r}'

    if (new_text := get_text_change(left, right)) is not None:
        yield f'change text of {path} to {new_text!r}'

    child_add = bin_diff(left, right)
    child_remove = bin_diff(left, right, invert=True)

    for child in child_remove:
        yield f'remove child {child.tag} at {path}'

    for child in child_add:
        yield f'add child {child.tag} at {path}'
        child_path = f'{path}/{child_segment(right, child)}'
        for change in tree_diff(ET.Element(child.tag), child, child_path):
            yield change

    for left_child, right_child in pair_common(left, right):
        child_path = f'{path}/{child_segment(left, left_child)}'
        for change in tree_diff(left_child, right_child, child_path):
            yield change

def xml_diff(bytes_left, bytes_right):
    """Compute a textual diff between two XML byte strings."""
    left = ET.fromstring(bytes_left.decode('utf-8'))
    right = ET.fromstring(bytes_right.decode('utf-8'))

    return ', '.join(change for change in tree_diff(left, right))