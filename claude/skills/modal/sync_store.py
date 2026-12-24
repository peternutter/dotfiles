#!/usr/bin/env python3
"""Mirror chosen paths between a local directory and a Modal Volume, 1:1.

The path relative to the local root is also the path on the Volume, so nothing needs
translating. It copies only the paths that you name; it is not a full sync.

    python3 sync_store.py --root data --volume my-store push datasets/train.jsonl
    python3 sync_store.py --root data --volume my-store pull adapters/run42
    python3 sync_store.py --root data --volume my-store ls adapters

MODAL_SYNC_ROOT and MODAL_SYNC_VOLUME can replace the two flags. Existing files are
overwritten; other files on the target side stay. Needs the `modal` CLI and credentials, no other package.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import modal_helpers as mh  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.environ.get("MODAL_SYNC_ROOT"), help="local root directory")
    ap.add_argument("--volume", default=os.environ.get("MODAL_SYNC_VOLUME"), help="Volume name")
    ap.add_argument("verb", choices=["push", "pull", "ls"])
    ap.add_argument("paths", nargs="*", help="paths relative to the root")
    args = ap.parse_args()
    if not args.volume:
        ap.error("set --volume or MODAL_SYNC_VOLUME")

    if args.verb == "ls":
        for path in args.paths or ["/"]:
            print(mh.ls(args.volume, path))
        return

    if not args.root:
        ap.error("set --root or MODAL_SYNC_ROOT")
    if not args.paths:
        ap.error(f"{args.verb} needs at least one path")
    root = Path(args.root).resolve()
    locals_ = [(root / p).resolve() for p in args.paths]
    for given, local in zip(args.paths, locals_):  # check all before the first transfer
        if root not in local.parents:
            ap.error(f"{given!r} is not below the root {root}")
        if args.verb == "push" and not local.exists():
            ap.error(f"nothing to push at {local}")

    if args.verb == "push":
        mh.ensure_volume(args.volume)
    for local in locals_:
        remote = "/" + local.relative_to(root).as_posix()
        if args.verb == "push":
            mh.put(args.volume, local, remote)
            print(f"push {local} -> {args.volume}:{remote}")
        else:
            mh.get(args.volume, remote, local)
            print(f"pull {args.volume}:{remote} -> {local}")


if __name__ == "__main__":
    main()
