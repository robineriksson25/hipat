"""Convert option diffs from the old tab-indented format to the new path-based format.

The old format (produced by a previous version of ``linker.xml_differ``) emitted a
context line for every visited element::

    in postproInsParameters:
        in gps:
            add child operatingMode at gps
            in operatingMode:
                add attr 'from' to operatingMode with value '3180'

The new format emits one instruction per change, referencing each element by its full
slash-delimited path and separating instructions with commas::

    add child operatingMode at postproInsParameters/gps,
    add attr 'from' to postproInsParameters/gps/operatingMode with value '3180'

This module rewrites the ``gendi_diff`` and ``postpro_diff`` fields of ``*.opt.json``
option files in place (see :func:`migrate_option_file`) and exposes :func:`convert_diff`
for reuse.

Usage::

    python -m linker.migrate_option_format <file-or-directory> [--no-backup] [--dry-run]
"""

import argparse
import json
import re
import sys
from pathlib import Path

CONTEXT_RE = re.compile(r"^in (?P<tag>[^:]+):$")

# Each pattern captures (head, tag-reference, optional-tail). The tag reference is the
# element the instruction targets in the old format; it is replaced with the full path.
INSTRUCTION_PATTERNS = [
    re.compile(r"^(add attr '.*?' to )(\S+)( with value .+)$"),
    re.compile(r"^(remove attr '.*?' of )(\S+)$"),
    re.compile(r"^(change attr '.*?' of )(\S+)( to .+)$"),
    re.compile(r"^(change text of )(\S+)( to .+)$"),
    re.compile(r"^(remove child \S+ at )(\S+)$"),
    re.compile(r"^(add child \S+ at )(\S+)$"),
]


def _build_path(entries) -> str:
    """Build a slash path from stack entries, adding a [i] index only for repeated siblings."""
    parts = []
    for tag, index, _ in entries:
        parts.append(f"{tag}[{index}]" if index > 0 else tag)
    return "/".join(parts)


def _rewrite_instruction(line: str, path: str) -> str:
    for pattern in INSTRUCTION_PATTERNS:
        match = pattern.match(line)
        if match:
            groups = match.groups()
            head = groups[0]
            tail = groups[2] if len(groups) > 2 and groups[2] is not None else ""
            return f"{head}{path}{tail}"
    raise ValueError(f"Unrecognized instruction in old-format diff: {line!r}")


def convert_diff(old_text: str) -> str:
    """Convert a single old-format diff string to the new comma-separated path format."""
    if not old_text.strip():
        return old_text

    # Each stack entry is [tag, index, child_counts] where child_counts tracks how many
    # times each child tag has been entered under this element (to assign [i] indices).
    stack: list = []
    instructions: list[str] = []

    for raw_line in old_text.splitlines():
        if not raw_line.strip():
            continue

        depth = len(raw_line) - len(raw_line.lstrip("\t"))
        line = raw_line.strip()

        context_match = CONTEXT_RE.match(line)
        if context_match:
            tag = context_match.group("tag")
            del stack[depth:]
            if depth == 0:
                index = 0
            else:
                parent_counts = stack[depth - 1][2]
                index = parent_counts.get(tag, 0)
                parent_counts[tag] = index + 1
            stack.append([tag, index, {}])
            continue

        # Instruction lines sit one level below their context element.
        path = _build_path(stack[:depth])
        instructions.append(_rewrite_instruction(line, path))

    return ", ".join(instructions)


def migrate_option_file(path: Path, *, backup: bool = True, dry_run: bool = False) -> bool:
    """Migrate a single .opt.json file. Returns True if the file changed."""
    data = json.loads(path.read_text(encoding="utf-8"))

    changed = False
    for field in ("gendi_diff", "postpro_diff"):
        if field in data and isinstance(data[field], str):
            converted = convert_diff(data[field])
            if converted != data[field]:
                data[field] = converted
                changed = True

    if not changed or dry_run:
        return changed

    if backup:
        path.with_suffix(path.suffix + ".bak").write_text(
            path.read_text(encoding="utf-8"), encoding="utf-8"
        )

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return changed


def _iter_option_files(target: Path):
    if target.is_dir():
        yield from sorted(target.glob("*.opt.json"))
    else:
        yield target


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("target", type=Path, help="An .opt.json file or a directory of them.")
    parser.add_argument("--no-backup", action="store_true", help="Do not write .bak backups.")
    parser.add_argument(
        "--dry-run", action="store_true", help="Report what would change without writing."
    )
    args = parser.parse_args(argv)

    if not args.target.exists():
        parser.error(f"Path does not exist: {args.target}")

    files = list(_iter_option_files(args.target))
    if not files:
        print(f"No .opt.json files found under {args.target}")
        return 0

    for file in files:
        try:
            changed = migrate_option_file(
                file, backup=not args.no_backup, dry_run=args.dry_run
            )
        except (ValueError, json.JSONDecodeError) as error:
            print(f"SKIP  {file.name}: {error}")
            continue

        if changed:
            print(f"{'WOULD MIGRATE' if args.dry_run else 'MIGRATED'}  {file.name}")
        else:
            print(f"UNCHANGED     {file.name}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
