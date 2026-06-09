"""Turn a normalized sync target into an rsync command, and run it."""
import os
import shlex
import sys

from .errors import CodesyncError


def _ssh_command(target):
    """The ssh invocation (binary + options) used as rsync's transport."""
    ssh = ["ssh"]
    if target.get("key"):
        ssh += ["-i", os.path.expanduser(str(target["key"]))]
    if target.get("port"):
        ssh += ["-p", str(target["port"])]
    return ssh


def _host_spec(target):
    """`[user@]host` for the rsync remote spec."""
    host = target["host"]
    if target.get("user"):
        host = f"{target['user']}@{host}"
    return host


def _mkpath_rsync_path(remote_path):
    """A --rsync-path value that creates the destination dir, then runs rsync —
    all as the remote command of rsync's *single* SSH connection, so auth happens
    once. rsync appends its own ` --server …` after this string, so the remote
    runs: `mkdir -p -- <dir> && rsync --server …`."""
    return f"mkdir -p -- {shlex.quote(remote_path)} && rsync"


def build_command(target, direction, dry_run=False, verbose=False):
    """Assemble the rsync argv for `direction` ('push' or 'pull')."""
    # Trailing-slash semantics: sync the *contents* of the source dir into the
    # destination (not a nested copy). What matters to rsync is the source slash,
    # so normalize both sides to a single "/".
    local_path = os.path.expanduser(target["local"]).rstrip("/") + "/"
    remote_path = target["remote"].rstrip("/") or "."      # relative to remote $HOME
    remote_spec = f"{_host_spec(target)}:{remote_path}/"

    # SSH transport built from the YAML (no ~/.ssh/config needed).
    cmd = ["rsync", "-e", " ".join(_ssh_command(target)), *target["rsync_flags"]]
    if dry_run:
        cmd.append("-n")
    if verbose:
        cmd += ["-v", "--progress"]
    cmd += [f"--exclude={pat}" for pat in target["exclude"]]

    if direction == "push":                                # local -> remote
        # Create the remote dir in rsync's own connection (single auth). Skipped
        # on --dry-run, which must not change anything on the remote.
        if not dry_run:
            cmd.append("--rsync-path=" + _mkpath_rsync_path(remote_path))
        cmd += [local_path, remote_spec]
    else:                                                  # pull: remote -> local
        cmd += [remote_spec, local_path]
    return cmd


def ensure_local_dir(target):
    """Create the local destination directory (and parents) before a pull."""
    os.makedirs(os.path.expanduser(target["local"]), exist_ok=True)


def run(cmd):
    """Print the exact command, then exec rsync (its exit code becomes ours)."""
    print(" ".join(shlex.quote(part) for part in cmd))
    sys.stdout.flush()    # execvp won't flush our buffer
    try:
        os.execvp(cmd[0], cmd)
    except FileNotFoundError:
        raise CodesyncError("rsync not found on PATH — please install rsync", code=127)
