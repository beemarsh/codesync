"""Command-line interface: parse args, resolve config -> rsync, handle errors."""
import argparse
import os
import sys

from .config import find_config, load_config, resolve
from .errors import CodesyncError
from .rsync import build_command, ensure_local_dir, run


def _inject_default_command(argv):
    """Allow `codesync <system> <location>` as shorthand for `codesync push ...`.
    If the first positional token isn't an explicit verb, prepend 'push'."""
    for tok in argv:
        if not tok.startswith("-"):
            return list(argv) if tok in ("push", "pull") else ["push", *argv]
    return list(argv)   # only options / empty: let argparse show help or usage


def build_parser():
    parser = argparse.ArgumentParser(
        prog="codesync",
        description="Sync local dirs to remote systems over SSH (rsync). "
                    "Connection details live in codesync.yaml.")
    sub = parser.add_subparsers(dest="command", required=True, metavar="{push,pull}")
    for name, blurb in (("push", "local -> remote (the default)"),
                        ("pull", "remote -> local")):
        p = sub.add_parser(name, help=blurb)
        p.add_argument("system", nargs="?",
                       help="system id from codesync.yaml (omit if only one)")
        p.add_argument("location", nargs="?",
                       help="location id under that system (omit if the system has one)")
        p.add_argument("--dry-run", action="store_true",
                       help="pass -n to rsync (preview, transfer nothing)")
        p.add_argument("-v", "--verbose", action="store_true",
                       help="pass -v --progress to rsync")
    return parser


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    args = build_parser().parse_args(_inject_default_command(argv))
    try:
        config = load_config(find_config(os.getcwd()))
        target = resolve(config, args.system, args.location)
        cmd = build_command(target, args.command, args.dry_run, args.verbose)
        if args.command == "pull" and not args.dry_run:
            ensure_local_dir(target)               # mkdir -p locally before pulling
        # push creates the remote dir inside rsync's own connection (see rsync.py)
        run(cmd)    # execs rsync; returns only if rsync fails to launch
    except CodesyncError as err:
        print(f"codesync: error: {err}", file=sys.stderr)
        sys.exit(err.code)
