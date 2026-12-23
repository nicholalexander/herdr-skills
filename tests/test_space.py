"""Tests for skills/herdr-layouts/scripts/space.py, run against a fake `herdr`.

The fake keeps its state in a JSON file and logs every call, so nothing here needs or
touches a real Herdr session.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "skills", "herdr-layouts", "scripts", "space.py")

FAKE = r'''#!%s
import json, os, sys
path = os.environ["FAKE_STATE"]
s = json.load(open(path))
args = sys.argv[1:]
s["log"].append(args)
def opt(name):
    return args[args.index(name) + 1] if name in args else None
def reply(**result):
    json.dump(s, open(path, "w"))
    print(json.dumps({"result": result}))
    sys.exit(0)
def fail(code, message):
    json.dump(s, open(path, "w"))
    print(json.dumps({"error": {"code": code, "message": message}}), file=sys.stderr)
    sys.exit(1)
def add_pane(ws, cwd):
    s["n"] += 1
    pane = {"pane_id": f"{ws}:p{s['n']}", "workspace_id": ws, "cwd": cwd}
    s["snap"]["panes"].append(pane)
    return pane
head = args[:2]
if head == ["api", "snapshot"]:
    reply(snapshot=s["snap"])
if head == ["workspace", "create"]:
    ws = {"workspace_id": "w9", "label": opt("--label")}
    s["snap"]["workspaces"].append(ws)
    reply(workspace=ws, root_pane=add_pane("w9", opt("--cwd")))
if head == ["pane", "split"]:
    reply(pane=add_pane(args[2].split(":")[0], opt("--cwd")))
if head == ["pane", "process-info"]:
    info = s["procs"].get(opt("--pane"), {"shell_pid": 1, "foreground_processes": [
        {"pid": 1, "name": "zsh", "argv": ["-zsh"]}]})
    reply(process_info=info)
if head == ["pane", "read"]:
    print("\n Trust this folder?\n\n   Yes, I trust this folder\n")
    sys.exit(0)
if head == ["agent", "start"]:
    if s.get("agent_error"):
        fail(s["agent_error"], "agent is blocked during startup")
    reply(agent={"name": args[2]})
if head == ["workspace", "close"]:
    s["snap"]["workspaces"] = [w for w in s["snap"]["workspaces"] if w["workspace_id"] != args[2]]
    s["snap"]["focused_workspace_id"] = s.get("focus_after_close") or \
        s["snap"]["focused_workspace_id"]
    reply(type="ok")
if head == ["workspace", "focus"]:
    s["snap"]["focused_workspace_id"] = args[2]
    reply(type="ok")
fail("unknown", "the fake does not know: " + " ".join(args))
''' % sys.executable


class SpaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.realpath(tmp.name)
        self.state_path = os.path.join(self.dir, "state.json")
        fake = os.path.join(self.dir, "herdr")
        with open(fake, "w") as f:
            f.write(FAKE)
        os.chmod(fake, 0o755)
        self.project = os.path.join(self.dir, "2 Demo.App")
        os.mkdir(self.project)
        self.save({"n": 10, "log": [], "procs": {}, "snap": {
            "focused_workspace_id": "w1",
            "workspaces": [{"workspace_id": "w1", "label": "home", "focused": True},
                           {"workspace_id": "w2", "label": "demo"}],
            "agents": [{"pane_id": "w2:p1", "name": "demo"}],
            "panes": [
                {"pane_id": "w1:p1", "workspace_id": "w1", "agent": "claude",
                 "agent_status": "working", "cwd": "/x"},
                {"pane_id": "w2:p1", "workspace_id": "w2", "agent": "claude",
                 "agent_status": "idle", "cwd": "/y", "terminal_title_stripped": "Fix it"},
                {"pane_id": "w2:p2", "workspace_id": "w2", "cwd": "/y", "label": "dev"}]}})

    def save(self, state):
        with open(self.state_path, "w") as f:
            json.dump(state, f)

    def load(self):
        with open(self.state_path) as f:
            return json.load(f)

    def change(self, **values):
        self.save({**self.load(), **values})

    def space(self, *args, **env):
        proc = subprocess.run(
            [sys.executable, "-B", SCRIPT, *args], capture_output=True, text=True,
            env={**os.environ, "PATH": self.dir + os.pathsep + os.environ["PATH"],
                 "FAKE_STATE": self.state_path, "HERDR_ENV": "1",
                 "HERDR_WORKSPACE_ID": "w1", **env})
        return proc.returncode, proc.stdout + proc.stderr

    def calls(self, *head):
        return [c for c in self.load()["log"] if c[:len(head)] == list(head)]

    def test_list_shows_agents_and_commands(self):
        self.change(procs={"w2:p2": {"shell_pid": 1, "foreground_process_group_id": 5,
                                     "foreground_processes": [
                                         {"pid": 6, "argv": ["helper"]},
                                         {"pid": 5, "argv": ["/usr/bin/bun", "run", "dev"]}]}})
        code, out = self.space("list")
        self.assertEqual(code, 0)
        self.assertIn("w1  home  <- user is viewing", out)
        self.assertIn("w2:p1  claude demo idle  Fix it  (/y)", out)
        self.assertIn("w2:p2 [dev]  shell  bun run dev  (/y)", out)
        code, out = self.space("list", "demo")
        self.assertNotIn("w1:p1", out)

    def test_new_builds_the_layout_without_taking_focus(self):
        code, out = self.space("new", self.project)
        self.assertEqual(code, 0, out)
        self.assertIn("left w9:p11, top right w9:p12, bottom right w9:p13", out)
        self.assertEqual(self.calls("workspace", "create")[0][2:],
                         ["--cwd", self.project, "--label", "2 Demo.App", "--no-focus"])
        self.assertEqual([c[2:5] for c in self.calls("pane", "split")],
                         [["w9:p11", "--direction", "right"], ["w9:p12", "--direction", "down"]])
        self.assertTrue(all("--no-focus" in c for c in self.calls("pane", "split")))
        self.assertEqual(self.calls("agent", "start")[0][2:],
                         ["a-2-demo-app", "--kind", "claude", "--pane", "w9:p11"])

    def test_agent_names_stay_unique(self):
        state = self.load()
        state["snap"]["agents"] = [{"pane_id": "w2:p1", "name": "a-2-demo-app"}]
        self.save(state)
        self.space("new", self.project)
        self.assertEqual(self.calls("agent", "start")[0][2], "a-2-demo-app-2")

    def test_new_leaves_a_startup_dialog_to_the_user(self):
        self.change(agent_error="agent_not_ready")
        code, out = self.space("new", self.project)
        self.assertEqual(code, 3)
        self.assertIn("Trust this folder?", out)
        self.assertEqual(self.calls("pane", "send-keys") + self.calls("agent", "send-keys"), [])

    def test_new_refuses_a_duplicate_or_a_missing_folder(self):
        code, out = self.space("new", self.project, "--label", "demo")
        self.assertEqual((code, "already open: w2" in out), (1, True))
        missing = os.path.join(self.dir, "later")
        self.assertEqual(self.space("new", missing)[0], 1)
        self.assertEqual(self.calls("workspace", "create"), [])
        self.assertEqual(self.space("new", missing, "--mkdir", "--no-agent")[0], 0)
        self.assertTrue(os.path.isdir(missing))
        self.assertEqual(self.calls("agent", "start"), [])

    def test_close_refuses_the_callers_own_space(self):
        code, out = self.space("close", "home", "--force")
        self.assertEqual((code, "ends this session" in out), (1, True))
        self.assertEqual(self.calls("workspace", "close"), [])

    def test_close_stops_when_something_is_running(self):
        for procs, said in (
                ({"shell_pid": 1, "foreground_processes": [{"pid": 7, "argv": ["make"]}]}, "make"),
                ({"shell_pid": 1}, "perhaps under sudo")):  # what Herdr reports under sudo
            self.change(procs={"w2:p2": procs})
            code, out = self.space("close", "demo")
            self.assertEqual((code, said in out), (1, True), out)
        self.change(procs={})
        state = self.load()
        state["snap"]["panes"][1]["agent_status"] = "blocked"
        self.save(state)
        self.assertEqual(self.space("close", "demo")[0], 1)
        self.assertEqual(self.calls("workspace", "close"), [])
        self.assertEqual(self.space("close", "demo", "--force")[0], 0)
        self.assertEqual(self.calls("workspace", "close"), [["workspace", "close", "w2"]])

    def test_close_puts_the_users_view_back_only_if_closing_moved_it(self):
        code, out = self.space("close", "w2")
        self.assertEqual((code, self.calls("workspace", "focus")), (0, []))
        self.setUp()
        self.change(focus_after_close="w5")
        code, out = self.space("close", "w2")
        self.assertIn("moved it back to w1", out)
        self.assertEqual(self.calls("workspace", "focus"), [["workspace", "focus", "w1"]])

    def test_close_does_not_refocus_the_space_it_closed(self):
        state = self.load()
        state["snap"]["focused_workspace_id"], state["focus_after_close"] = "w2", "w1"
        self.save(state)
        self.assertEqual(self.space("close", "demo")[0], 0)
        self.assertEqual(self.calls("workspace", "focus"), [])

    def test_unknown_and_ambiguous_names(self):
        self.assertIn("open spaces: home, demo", self.space("list", "nope")[1])
        state = self.load()
        state["snap"]["workspaces"].append({"workspace_id": "w3", "label": "demo"})
        self.save(state)
        code, out = self.space("close", "demo")
        self.assertEqual((code, "use an ID: w2, w3" in out), (1, True))

    def test_outside_herdr_it_does_nothing(self):
        code, _ = self.space("list", HERDR_ENV="")
        self.assertEqual((code, self.load()["log"]), (1, []))


if __name__ == "__main__":
    unittest.main()
