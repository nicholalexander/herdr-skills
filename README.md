# herdr-skills

Skills and a hook for coding agents running inside [Herdr](https://herdr.dev), the
terminal workspace manager for agents.

| Piece | What it does |
|---|---|
| `skills/herdr-layouts` | Opening, closing, renaming and laying out spaces: the default project layout (Claude full height left, two shells right, modelled on the `plainstep` space), runs the user can watch, resetting a stuck pane, pane rotation, focus-safety rules, and the controlplane space with its `maremma` dashboard (required; see below). |
| `skills/herdr-layouts/scripts/space.py` | `list`, `new` and `close` for spaces, Python stdlib. Never takes the user's focus, never answers a startup dialog, and refuses to close a space that still has something running or that it is called from. |
| `hooks/herdr-context.sh` | SessionStart hook: tells the agent it is inside Herdr (pane/tab/workspace IDs, detach keys, destructive commands). Silent outside Herdr. |

Herdr's own CLI skill is not vendored here; agents get it from `herdr --skill`, so it
always matches the installed binary. Herdr's `herdr-agent-state.sh` hook is installed
by Herdr's Claude integration and is not part of this repo either.

## controlplane and maremma

The skill treats a `controlplane` space as part of every setup, with the `maremma`
agent dashboard in its right-hand pane. maremma lives in its own repo, expected at
`~/work/maremma`; the skill clones it from your GitHub account if it is missing.

## Install

### Claude Code (plugin: skill + hook)

```
/plugin marketplace add nicholalexander/herdr-skills
/plugin install herdr-skills@herdr-skills
```

If you already wired `herdr-context.sh` into `settings.json` by hand, remove that
entry, or the context is injected twice.

### Any agent that reads SKILL.md folders

```sh
git clone https://github.com/nicholalexander/herdr-skills.git
cd herdr-skills
./install.sh                    # copies into ~/.claude/skills
./install.sh ~/.codex/skills    # or another agent's skills directory
./install.sh --link             # symlink, so `git pull` updates the skill
```

Existing skill folders are skipped unless you pass `--force`. For the hook in a
non-Claude agent, run `hooks/herdr-context.sh` from that agent's session-start hook
and feed its stdout into context.

## Tests

```sh
sh tests/run.sh                 # includes tests/test_space.py, against a fake herdr
claude plugin validate .
```
