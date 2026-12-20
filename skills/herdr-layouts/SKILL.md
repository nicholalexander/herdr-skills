---
name: herdr-layouts
description: Preferred Herdr workspace layouts and pane moves. Use whenever the user asks to create, set up, rebuild or rearrange a Herdr workspace (space), tab or pane layout, rotate panes, or build or repair the controlplane space and its maremma dashboard. Requires HERDR_ENV=1.
---

# Herdr layouts

These are layout preferences. For CLI syntax and safety rules, run `herdr --skill`
first; the installed binary is the authority on commands. Act on Herdr only when the
user asks. If the user asks for a different layout, follow the request.

## Focus safety

Some Herdr commands move the user's keyboard focus and switch the space they are
viewing, so their keystrokes land in the wrong pane without warning. Observed with
Herdr 0.9.x:

- Move focus: `herdr pane zoom <pane> --on`, `herdr pane swap`, and `herdr pane close`
  (closing a pane in another space switched the user's view to that space).
- Did not move focus: `pane rename`, `pane run`, `pane read`, `pane report-agent`,
  and `pane split` / `workspace create` with `--no-focus`.

Before any command that may move focus, record `focused_workspace_id` and
`focused_pane_id` from `herdr api snapshot` (under `.result.snapshot`). Afterwards,
restore them with `herdr workspace focus <ws>` and check the snapshot again.
`herdr pane focus` only moves by `--direction` from a reference pane and cannot
target a pane ID. Tell the user if focus moved.

## Project workspace (default)

Three panes, two columns, one tab: Claude Code full height on the left, two shells
stacked on the right. The reference is the `plainstep` space (project `~/work/plainstep`):
if it is open, compare against its layout with `herdr api snapshot` when unsure.

```
┌───────────────┬───────────────┐
│               │ shell         │
│ Claude Code   ├───────────────┤
│ (full height) │ shell         │
└───────────────┴───────────────┘
```

- Label: the project folder's name.
- All three panes start in the project folder.
- Claude Code runs in the left pane. Use the project name as the agent name,
  adjusted to match `[a-z][a-z0-9_-]{0,31}` and to be unique among live agents.
- Use `--no-focus` unless the user asks to switch to the new space.

Split in this order, reading each new ID from the returned JSON:

```bash
herdr workspace create --cwd <dir> --label <name> --no-focus          # .result.root_pane.pane_id = left
herdr pane split <left>  --direction right --cwd <dir> --no-focus     # .result.pane.pane_id = top-right
herdr pane split <top-right> --direction down --cwd <dir> --no-focus  # bottom-right
herdr agent start <name> --kind claude --pane <left>
```

## Rotating panes

Rotate the three panes of a project workspace through its slots. Call the panes by
their current slot: `A` = left (full height), `B` = top-right, `C` = bottom-right.
Read the real IDs from `herdr api snapshot` (`.result.snapshot.layouts`, match by rect
x/y); do not assume them, since earlier swaps change which ID sits where.

- **Counter-clockwise** (B -> left, A -> bottom-right, C -> top-right). Use this to bring
  a Claude working in the right column into the main left slot. Tested.
  ```bash
  herdr pane swap --source-pane <B> --target-pane <A>   # B left, A top-right
  herdr pane swap --source-pane <A> --target-pane <C>   # A bottom-right, C top-right
  ```
- **Clockwise** (A -> top-right, B -> bottom-right, C -> left). Derived, not yet run;
  check the rects after the first use.
  ```bash
  herdr pane swap --source-pane <C> --target-pane <A>   # C left, A bottom-right
  herdr pane swap --source-pane <A> --target-pane <B>   # A top-right, B bottom-right
  ```

Panes keep their processes and agents; only positions change. `pane swap` moves focus,
so follow **Focus safety** above. Verify the result from the snapshot rects.

## Controlplane workspace (required)

Every Herdr setup has a `controlplane` space. It is the space for watching and steering
the agents in all the other spaces, and it is first in the space list. If it is
missing, build it before other layout work and tell the user. One tab, two columns:
the left column has two rows, the right pane is full height.

```
┌───────────────┬───────────────┐
│ steering      │               │
│ agent         │ maremma       │
├───────────────┤ (full height) │
│ shell         │               │
└───────────────┴───────────────┘
```

- Top-left: Claude Code steering agent, cwd `~`.
- Bottom-left: plain shell, cwd `~`.
- Right: the `maremma` dashboard, pane label `maremma`. Keep it full height so it has
  room for every agent's detail lines.

### maremma

`maremma` is the agent dashboard (named after a dog that guards the herd). It is a
one-file Python stdlib program in its own git repo at `~/work/maremma`.

- If `~/work/maremma` is missing, clone it from the user's GitHub account
  (`gh repo clone maremma ~/work/maremma`) before building the space. If that fails,
  stop and ask the user; do not substitute another dashboard.
- Its README holds the layout, keys, display legend, and the relaunch and rebuild
  commands. Read `~/work/maremma/README.md` before rebuilding the space or relaunching
  the dashboard.
- Tests: `python3 -B -m unittest discover -s ~/work/maremma`.
- The steering session starts in `~`, so the repo path is not discoverable from the
  cwd; it is always `~/work/maremma`.

maremma is not read-only. On a key or click it jumps to an agent (`herdr agent focus`)
and sends prompts to agents (Herdr socket API `agent.prompt`). Handle it with care:

- Before sending keys or text to its pane, read the pane (`herdr pane read`) and check
  which view it is in and what is selected. `p` opens a prompt line to the selected
  agent, and Enter sends that prompt for real.
- Stop it with `herdr pane send-keys <pane> ctrl+c`. `q` quits only from the list
  view; text sent after a failed `q` is typed into the dashboard as commands.
- Test changes in a development copy in a temporary tab (`herdr tab create
  --no-focus`) and close the tab afterwards. Leave the user's running pane on the old
  code until tests and a live run pass.
- Herdr refuses `agent prompt` for an agent faked with `pane report-agent`; testing
  prompt sending needs a real agent.
