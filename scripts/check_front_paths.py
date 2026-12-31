"""List paths touched by several fronts since their respective forks (local Git)."""
import argparse
from collections import defaultdict
import os
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args])


def resolve(ref):
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip().decode("ascii")


def paths(base, head):
    # A rename affects both owners. Refuse an ambiguous common ancestor.
    ancestors = git("merge-base", "--all", base, head).splitlines()
    if len(ancestors) != 1:
        raise ValueError(f"Base commune ambiguë pour {head}")
    data = git("diff", "--no-renames", "--name-only", "-z", ancestors[0].decode("ascii"), head, "--")
    return set(data.split(b"\0")) - {b""}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("fronts", nargs="+")
    args = parser.parse_args()
    if len(args.fronts) < 2 or len(set(args.fronts)) != len(args.fronts):
        parser.error("Indiquer au moins deux références distinctes")
    owners = defaultdict(list)
    try:
        base = resolve(args.base)
        print(f"Base {base}")
        for ref in args.fronts:
            head = resolve(ref)
            changed = paths(base, head)
            print(f"{ref} {head} ({len(changed)})")
            for path in changed:
                owners[path].append(ref)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))

    overlaps = sorted(path for path, refs in owners.items() if len(refs) > 1)
    for path in overlaps:
        print(repr(os.fsdecode(path)), *owners[path])
    print(f"Chemins communs à relire : {len(overlaps)}")
    return int(bool(overlaps))


if __name__ == "__main__":
    sys.exit(main())
