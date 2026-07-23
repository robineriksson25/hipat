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

def tree_diff(left, right, indent = 0):
    """Recursively generate human-readable diff instructions between two XML elements."""
    out = lambda string: indent * '\t' + string
    yield out(f'in {left.tag}:')
    indent += 1
    l_attr, r_attr = left.attrib, right.attrib

    for name, value in get_attr_add(l_attr, r_attr).items():
        yield out(f'add attr {name!r} to {left.tag} with value {value!r}')

    for name in get_attr_remove(l_attr, r_attr):
        yield out(f'remove attr {name!r} of {left.tag}')

    for name, value in get_attr_change(l_attr, r_attr).items():
        yield out(f'change attr {name!r} of {left.tag} to {value!r}')

    if (new_text := get_text_change(left, right)) is not None:
        yield out(f'change text of {left.tag} to {new_text!r}')
    
    child_add = bin_diff(left, right)
    child_remove = bin_diff(left, right, invert=True)
     
    for child in child_remove:
        yield out(f'remove child {child.tag} at {left.tag}')

    for child in child_add:
        yield out(f'add child {child.tag} at {left.tag}')
        for change in tree_diff(ET.Element(child.tag), child, indent):
            yield change

    for left_child, right_child in pair_common(left, right):
        for change in tree_diff(left_child, right_child, indent):
            yield change

def xml_diff(bytes_left, bytes_right):
    """Compute a textual diff between two XML byte strings."""
    left = ET.fromstring(bytes_left.decode('utf-8'))
    right = ET.fromstring(bytes_right.decode('utf-8'))

    return '\n'.join(change for change in tree_diff(left, right))