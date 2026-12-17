#!/usr/bin/env python3
"""Create a client folder from clients/_template.

The research skills read one shared set of account lists in .claude/context/,
which works for exactly one business. This gives each client their own lists and
their own output folder, so two clients' runs cannot land in the same pile.

Usage:
    python3 scripts/new_client.py "Example Client Name"
    python3 scripts/new_client.py "Another Example Co" --slug another-example
"""

import argparse
import re
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = REPO_ROOT / "clients" / "_template"
CLIENTS = REPO_ROOT / "clients"

# Platforms a client folder gets a research directory for. video-content-analyzer
# writes into whichever platform folder the run belongs to, so it needs no entry.
PLATFORMS = ("x", "instagram", "tiktok", "youtube")


def slugify(name: str) -> str:
    """Turn a client name into a folder name that is safe on every filesystem."""
    slug = name.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a client folder from clients/_template.")
    parser.add_argument("name", help="The client's name, as you would write it")
    parser.add_argument("--slug", default=None,
                        help="Folder name to use instead of one derived from the name")
    args = parser.parse_args()

    if not TEMPLATE.is_dir():
        print(f"Error: template not found at {TEMPLATE}")
        return 1

    slug = args.slug or slugify(args.name)
    if not slug:
        print(f"Error: '{args.name}' does not reduce to a usable folder name."
              " Pass one with --slug.")
        return 1
    if slug.startswith("_"):
        print(f"Error: '{slug}' starts with an underscore, which is reserved"
              " for the template.")
        return 1

    target = CLIENTS / slug
    if target.exists():
        print(f"Error: {target.relative_to(REPO_ROOT)} already exists."
              " Nothing was changed.")
        return 1

    shutil.copytree(TEMPLATE, target)

    # Put the client's name at the top of client.md so the folder is not
    # anonymous, and leave the rest of the template to be filled in by hand.
    client_md = target / "client.md"
    if client_md.is_file():
        text = client_md.read_text()
        client_md.write_text(text.replace("# <Client name>", f"# {args.name}", 1))

    for platform in PLATFORMS:
        (target / "research" / platform).mkdir(parents=True, exist_ok=True)
        # Git does not track empty directories, and these are gitignored anyway,
        # but the folders being there means a run has somewhere to write.

    rel = target.relative_to(REPO_ROOT)
    print(f"Created {rel}")
    print()
    print("Next:")
    print(f"  1. Fill in {rel}/client.md")
    print(f"  2. Add accounts to the lists that apply. Leave the rest empty"
          f" rather than inventing accounts.")
    print(f"  3. Run research pointed at this client, for example:")
    print()
    print(f"     python3 .claude/skills/instagram-research/scripts/fetch_instagram.py \\")
    print(f"       --accounts-file {rel}/instagram-accounts.md \\")
    print(f"       --output {rel}/research/instagram/$(date +%Y-%m-%d_%H%M%S)/raw.json")
    print()
    print("This folder is gitignored. The repository is public and a client's"
          " name and account")
    print("lists are not ours to publish.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
