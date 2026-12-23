---
name: herdr-layouts
description: Open, close, rename and lay out Herdr workspaces (spaces) the way the user likes. Use whenever the user asks to start, reopen, close, rename, rebuild or rearrange a Herdr space, tab or pane ("start a space for X", "close this space"), reset a stuck pane, rotate panes, run something in a pane where they can watch it, or build or repair the controlplane space and its maremma dashboard. Requires HERDR_ENV=1.
---

# Herdr layouts

These are layout preferences. For CLI syntax and safety rules, run `herdr --skill`
first; the installed binary is the authority on commands. Act on Herdr only when the
user asks. If the user asks for a different layout, follow the request.

## Quick reference

`scripts/space.py` in this skill's folder does the common jobs with the checks below
built in. Prefer it to parsing `herdr` JSON by hand.

```bash
python3 <this skill's folder>/scripts/space.py list     # e.g. ~/.claude/skills/herdr-layouts
```

| The user says | Do |
|---|---|
| "what's open?" | `space.py list` (or `list <space>`): panes, agent states, shell commands |
| "start a space for X", "reopen X" | `space.py new <dir>`; add `--mkdir` if they want a new folder |
| "close X" | `space.py close <space>` |
| "close this space" | see **Closing a space** |
| "run it where I can see it" | see **Runs the user can watch** |
| "reset that pane" | see **Resetting a stuck pane** |

If you do need raw state, `herdr api snapshot` puts everything under
`.result.snapshot`: `workspaces`, `tabs`, `panes`, `agents`, `layouts`,
`focused_workspace_id`, `focused_pane_id`. Its IDs are named `workspace_id`, `tab_id`
and `pane_id`, never `id`. `herdr pane process-info` needs `--pane <id>`.

## Focus safety

Some Herdr commands move the user's keyboard focus and switch the space they are
viewing, so their keystrokes land in the wrong pane without warning. Observed with
Herdr 0.9.1:

| Command | Moves focus? |
|---|---|
| `pane zoom <pane> --on`, `pane swap` | yes |
| `pane close` in a space the user is not viewing | sometimes: seen both ways |
| `workspace close`, `tab close` in a space the user is not viewing | not seen to |
| `workspace create`, `tab create`, `pane split` with `--no-focus` | no |
| `agent start`, `pane rename`, `pane run`, `pane read`, `pane report-agent` | no |

Around a command that may move focus, read `focused_workspace_id` and
`focused_pane_id` immediately before and immediately after, in the same shell command.
If focus moved, put it back at once: `herdr agent focus <pane>` if the pane holds an
agent, otherwise `herdr workspace focus <ws>`. (`herdr pane focus` only moves by
`--direction` and cannot target a pane ID.) Tell the user it happened.

Do not "restore" focus later on. The user moves between spaces while you work, so a
change you notice after a while is probably theirs.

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

`space.py new <dir>` builds exactly this. By hand, split in this order, reading each new
ID from the returned JSON:

```bash
herdr workspace create --cwd <dir> --label <name> --no-focus          # .result.root_pane.pane_id = left
herdr pane split <left>  --direction right --cwd <dir> --no-focus     # .result.pane.pane_id = top-right
herdr pane split <top-right> --direction down --cwd <dir> --no-focus  # bottom-right
herdr agent start <name> --kind claude --pane <left>
```

**If the agent does not start.** `agent_not_ready` (exit status 3 from `space.py`)
usually means Claude Code is asking whether to trust the folder. The space itself is
fine. Do not answer the dialog: tell the user which space is waiting and what it asks.

**If the folder does not exist**, check the name with the user's other folders in
`~/work` before creating it. "Start a new space for X" is reason enough to create it.

## Closing a space

- `space.py close <space>` refuses if an agent there is working or blocked, or a shell
  is running something. Show the user what is running; use `--force` once they agree.
- A command that an agent put in the background does not show up in Herdr: the agent
  reads as `done` or `idle`. If the space has long runs, look for a `▹` line in
  `python3 -B ~/work/maremma/maremma.py --once --width 120 --height 200`.
- **Your own space.** Closing the space you run in kills your session in the middle of
  the command. Finish all other work, tell the user what is closing and what is
  unsaved, and only then run `herdr workspace close "$HERDR_WORKSPACE_ID"` as the last
  command.
- "Close X and start Y" is two jobs. If closing X is refused, say so and still start Y.

## Renaming a space or moving it to another folder

A new label is `herdr workspace rename <ws> <label>`. It does not change any pane's
folder or the agent's name. If the folder changes too and nothing in the space matters
yet, close it and make a new one. Otherwise run `cd <dir>` in each shell pane, and
restart the agent, because Claude Code keeps the folder it was started in.

## Runs the user can watch

A command started in the background of an agent's session is invisible to the user. For
a long run (a benchmark, a big build, a training job), or whenever they ask to see it,
give it a pane:

```bash
herdr pane split --current --direction down --ratio 0.55 --cwd "$PWD" --no-focus
herdr pane rename <new-pane> "<what it is>"
herdr pane run <new-pane> "<command>"
herdr pane read <new-pane> --source visible     # check that it really started
```

- `--ratio` is the share the original pane keeps.
- Prefer a command that prints progress and an estimate of the time left. Fit it to the
  pane: read the pane's size with `herdr pane layout --pane <new-pane>`.
- Stop it with `herdr pane send-keys <pane> ctrl+c`, then confirm with
  `herdr pane process-info --pane <pane>` that only the shell is left.
- When the run is over and the user has the result, close the pane you opened.

## Resetting a stuck pane

For a full-screen program that draws garbage or ignores keys:

1. Try `ctrl+l`, then `ctrl+c`, with `herdr pane send-keys`, and read the pane again.
2. A program started through `sudo` may ignore both, and `process-info` then lists no
   foreground process. Do not type the command again while the first copy is running:
   that text goes to the program, and can start a second copy when the first one quits.
3. Replace the pane: close it, split its neighbour in the same direction with
   `--no-focus`, and check that the old process is gone. Follow **Focus safety**.
4. Start the program again only if the user asked for that. If it needs `sudo`, leave
   the command for them to run.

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
the agents in all the other spaces, and it is first in the space list. Requests about
other spaces usually come from here, so never assume the user means this one. If it is
missing, build it before other layout work and tell the user. One tab, two columns:
the left column has two rows, the right pane is full height.

```
┌───────────────┬───────────────┐
│ steering      │               │
│ agent         │ maremma       │
├───────────────┤ (full height) │
│ second agent  │               │
│ or shell      │               │
└───────────────┴───────────────┘
```

- Top-left: Claude Code steering agent, cwd `~`.
- Bottom-left: a second Claude Code agent or a plain shell, cwd `~`. Build it as a shell;
  the user starts an agent there when they want one.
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

- `--once --width 120 --height 200` prints one plain frame and exits. It is the quickest
  way to see every agent's state, last message, workflow runs and background commands.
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
