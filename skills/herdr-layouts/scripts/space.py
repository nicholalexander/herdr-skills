#!/usr/bin/env python3
"""List, open and close Herdr workspaces (spaces) without moving the user's focus.

    space.py list [SPACE]                       spaces, their panes and what runs in them
    space.py new DIR [--label NAME] [--mkdir] [--no-agent]
    space.py close SPACE [--force]              SPACE is a label or a workspace ID

`new` builds the default project layout: Claude Code full height on the left, two
shells stacked on the right, all three in DIR. `close` refuses to close the space it
is called from, and stops if anything in the space is still running.

Exit status: 0 done, 1 refused or failed, 3 space built but its agent needs the user.
"""

import argparse
import json
import os
import re
import subprocess
import sys


class HerdrError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def run(*args):
    proc = subprocess.run(["herdr", *args], capture_output=True, text=True, timeout=60)
    if proc.returncode == 0:
        return proc.stdout
    try:
        error = json.loads(proc.stderr or proc.stdout)["error"]
        raise HerdrError(error.get("code"), error.get("message") or str(error))
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HerdrError(None, (proc.stderr or proc.stdout).strip() or "herdr failed") from None


def call(*args):
    return json.loads(run(*args))["result"]


def snapshot():
    return call("api", "snapshot")["snapshot"]


def short(text):
    """Write the home directory as ~."""
    home = os.path.expanduser("~")
    return re.sub(re.escape(home) + r"(?=/|\s|$)", "~", text)


def shell_command(pane_id):
    """What a shell pane runs in the foreground; None at a prompt."""
    try:
        info = call("pane", "process-info", "--pane", pane_id)["process_info"]
    except HerdrError as exc:
        return f"(unknown: {exc})"
    procs = info.get("foreground_processes")
    if not procs:  # seen with a program started through sudo
        return "(something Herdr cannot identify, perhaps under sudo)"
    procs = [p for p in procs if p.get("pid") != info.get("shell_pid")]
    if not procs:
        return None
    leader = next((p for p in procs if p.get("pid") == info.get("foreground_process_group_id")),
                  procs[0])
    argv = leader.get("argv")
    if argv:
        return short(" ".join([os.path.basename(argv[0]), *argv[1:]]))
    return leader.get("name") or "(unnamed process)"


def find(snap, wanted):
    hits = [w for w in snap["workspaces"] if wanted in (w["workspace_id"], w.get("label"))]
    if len(hits) == 1:
        return hits[0]
    if hits:
        raise SystemExit(f"{len(hits)} spaces are called {wanted}; use an ID: "
                         + ", ".join(w["workspace_id"] for w in hits))
    raise SystemExit(f"no space called {wanted}; open spaces: "
                     + ", ".join(str(w.get("label")) for w in snap["workspaces"]))


def describe(snap, space):
    """[(line, still_busy)] for each pane of a space."""
    names = {a["pane_id"]: a.get("name") for a in snap.get("agents") or []}
    out = []
    for pane in snap["panes"]:
        if pane["workspace_id"] != space["workspace_id"]:
            continue
        pane_id = pane["pane_id"]
        if pane.get("agent"):
            status = pane.get("agent_status")
            what = " ".join(x for x in (pane["agent"], names.get(pane_id), status) if x)
            title = pane.get("terminal_title_stripped")
            what += f"  {title}" if title else ""
            busy = status in ("working", "blocked")
        else:
            command = shell_command(pane_id)
            what, busy = "shell  " + (command or "at a prompt"), command is not None
        label = f" [{pane['label']}]" if pane.get("label") else ""
        cwd = pane.get("foreground_cwd") or pane.get("cwd") or ""
        out.append((f"{pane_id}{label}  {what}  ({short(cwd)})", busy))
    return out


def cmd_list(args):
    snap = snapshot()
    spaces = [find(snap, args.space)] if args.space else snap["workspaces"]
    for space in spaces:
        viewing = "  <- user is viewing" if space.get("focused") else ""
        print(f"{space['workspace_id']}  {space.get('label')}{viewing}")
        for line, _ in describe(snap, space):
            print("    " + line)
    return 0


def agent_name(label, taken):
    """A valid agent name ([a-z][a-z0-9_-]{0,31}) that no live agent uses."""
    base = re.sub(r"[^a-z0-9_-]+", "-", label.lower()).strip("-_") or "agent"
    if not base[0].isalpha():
        base = "a-" + base
    name, n = base[:32], 2
    while name in taken:
        name = f"{base[:32 - len(str(n)) - 1]}-{n}"
        n += 1
    return name


def cmd_new(args):
    path = os.path.abspath(os.path.expanduser(args.dir))
    label = args.label or os.path.basename(path)
    snap = snapshot()
    for space in snap["workspaces"]:
        if space.get("label") == label:
            print(f"a space called {label} is already open: {space['workspace_id']}")
            return 1
    if not os.path.isdir(path):
        if not args.mkdir:
            print(f"{path} does not exist; check the name, or pass --mkdir to create it")
            return 1
        os.makedirs(path)
        print(f"created {path}")

    made = call("workspace", "create", "--cwd", path, "--label", label, "--no-focus")
    space, left = made["workspace"]["workspace_id"], made["root_pane"]["pane_id"]
    print(f"space {space} ({label})")
    top = call("pane", "split", left, "--direction", "right", "--cwd", path,
               "--no-focus")["pane"]["pane_id"]
    bottom = call("pane", "split", top, "--direction", "down", "--cwd", path,
                  "--no-focus")["pane"]["pane_id"]
    print(f"left {left}, top right {top}, bottom right {bottom}")
    if args.no_agent:
        return 0

    name = agent_name(label, {a.get("name") for a in snap.get("agents") or []})
    try:
        call("agent", "start", name, "--kind", "claude", "--pane", left)
    except HerdrError as exc:
        print(f"the space is ready, but its agent {name} is not: {exc}")
        if exc.code == "agent_not_ready":
            print("It is probably showing a dialog, such as folder trust. The answer is the "
                  f"user's to give. On its screen ({left}):")
            screen = run("pane", "read", left, "--source", "visible")
            print("\n".join("    " + line for line in screen.splitlines() if line.strip()))
        return 3
    print(f"agent {name} is ready in {left}")
    return 0


def cmd_close(args):
    snap = snapshot()
    space = find(snap, args.space)
    space_id = space["workspace_id"]
    if space_id == os.environ.get("HERDR_WORKSPACE_ID"):
        print(f"{space_id} is the space you are running in, so closing it ends this session.\n"
              "Finish everything else and tell the user first. Then, as your last command:\n"
              f"    herdr workspace close {space_id}")
        return 1
    panes = describe(snap, space)
    busy = [line for line, is_busy in panes if is_busy]
    if busy and not args.force:
        print(f"not closed: {space.get('label')} still has something running")
        print("\n".join("    " + line for line in busy))
        print("Ask the user, then pass --force to close it anyway.")
        return 1
    # Read focus right before and right after: any longer and a change is likely the user's.
    before = snapshot()["focused_workspace_id"]
    run("workspace", "close", space_id)
    after = snapshot()["focused_workspace_id"]
    print(f"closed {space_id} ({space.get('label')})")
    print("\n".join("    " + line for line, _ in panes))
    if after != before and before != space_id:
        run("workspace", "focus", before)
        print(f"closing it moved the user's view to {after}; moved it back to {before}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("list")
    p.add_argument("space", nargs="?")
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("new")
    p.add_argument("dir")
    p.add_argument("--label", help="space name (default: the folder's name)")
    p.add_argument("--mkdir", action="store_true", help="create DIR if it is missing")
    p.add_argument("--no-agent", action="store_true", help="leave the left pane a shell")
    p.set_defaults(func=cmd_new)
    p = sub.add_parser("close")
    p.add_argument("space")
    p.add_argument("--force", action="store_true", help="close it even if something is running")
    p.set_defaults(func=cmd_close)
    args = ap.parse_args(argv)
    if os.environ.get("HERDR_ENV") != "1":
        print("not running inside Herdr (HERDR_ENV is not 1)")
        return 1
    try:
        return args.func(args)
    except HerdrError as exc:
        print(f"herdr: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
