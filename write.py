# Markdown folder tool with two separate commands:
#
#   export : combine markdown files into one log (title, date, body),
#            including ONLY files where frontmatter has lock: false
#            (a missing lock key counts as false).
#   lock   : set "lock: true" in the frontmatter of every markdown file
#            in the folder and all sub folders.
#
# Usage:
#   python md_tool.py export [folder] [output_file]
#   python md_tool.py lock   [folder] [--dry-run]

import argparse
import re
from pathlib import Path

# Matches a YAML frontmatter block at the very start of a file.
# Group 1 is the contents between the delimiters.
FRONTMATTER_RE = re.compile(
    r"\A\ufeff?---\s*\r?\n(.*?)\r?\n(?:---|\.\.\.)\s*(?:\r?\n|\Z)",
    re.DOTALL,
)

# Matches an existing "lock: ..." line inside the frontmatter block
LOCK_LINE_RE = re.compile(r"^lock[ \t]*:.*$", re.IGNORECASE | re.MULTILINE)


# ---------------------------------------------------------------- shared helpers

def parse_frontmatter(text):
    """Return (metadata dict, body text). Handles simple `key: value` YAML."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, text

    meta = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t", "#", "-")):
            key, _, value = line.partition(":")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            meta[key.strip().lower()] = value

    return meta, text[match.end():]


def get_title(meta, body, fallback):
    """Pick a title: frontmatter, then first '# ' heading, then filename."""
    if meta.get("title"):
        return meta["title"]
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def is_locked(meta):
    """True only if frontmatter says lock: true. Missing key = unlocked."""
    return meta.get("lock", "").strip().lower() == "true"


def find_markdown_files(folder):
    """Recursively find all .md files, sorted for a stable order."""
    return sorted(Path(folder).rglob("*.md"))


# ---------------------------------------------------------------- export module

def export_unlocked(folder, output="combined.txt"):
    """Write title, date and body of every file where lock is false."""
    files = find_markdown_files(folder)
    written = skipped = 0

    with open(output, "w", encoding="utf-8") as out:
        for path in files:
            text = path.read_text(encoding="utf-8", errors="replace")
            meta, body = parse_frontmatter(text)

            # Only include files that are NOT locked
            if is_locked(meta):
                skipped += 1
                continue

            out.write(f"TITLE: {get_title(meta, body, path.stem)}\n")
            out.write(f"DATE: {meta.get('date', 'N/A')}\n\n")
            out.write(body.strip() + "\n")
            out.write("\n" + "=" * 60 + "\n\n")
            written += 1

    print(f"Wrote {written} unlocked files to {output} "
          f"(skipped {skipped} locked)")


# ---------------------------------------------------------------- lock module

def set_lock_true(text):
    """Return text with 'lock: true' set in its frontmatter.

    - Existing lock line  -> replaced
    - Frontmatter, no lock -> lock line added at the end of the block
    - No frontmatter       -> a new frontmatter block is added at the top
    Original line endings are preserved.
    """
    newline = "\r\n" if "\r\n" in text else "\n"
    match = FRONTMATTER_RE.match(text)

    if not match:
        return f"---{newline}lock: true{newline}---{newline}{text}"

    block = match.group(1)
    if LOCK_LINE_RE.search(block):
        new_block = LOCK_LINE_RE.sub("lock: true", block)
    else:
        new_block = f"{block}{newline}lock: true"

    return text[:match.start(1)] + new_block + text[match.end(1):]


def lock_all(folder, dry_run=False):
    """Set lock: true on every markdown file under folder."""
    files = find_markdown_files(folder)
    changed = already = 0

    for path in files:
        # newline="" keeps original line endings untouched on read and write
        with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
            text = f.read()

        meta, _ = parse_frontmatter(text)
        if is_locked(meta):
            already += 1
            continue

        if not dry_run:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(set_lock_true(text))
        changed += 1
        print(f"{'Would lock' if dry_run else 'Locked'}: {path}")

    verb = "would be locked" if dry_run else "locked"
    print(f"{changed} files {verb}, {already} already locked")


# ---------------------------------------------------------------- command line

def build_parser():
    parser = argparse.ArgumentParser(description="Export or lock markdown files.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_export = sub.add_parser("export", help="combine files where lock is false")
    p_export.add_argument("folder", nargs="?", default=".")
    p_export.add_argument("output", nargs="?", default="combined.txt")

    p_lock = sub.add_parser("lock", help="set lock: true on all markdown files")
    p_lock.add_argument("folder", nargs="?", default=".")
    p_lock.add_argument("--dry-run", action="store_true",
                        help="show what would change without writing")
    return parser


if __name__ == "__main__":
    args = build_parser().parse_args()
    if args.command == "export":
        export_unlocked(args.folder, args.output)
    else:
        lock_all(args.folder, args.dry_run)