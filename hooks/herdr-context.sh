#!/bin/sh
# Custom hook (not managed by herdr): tells Claude it is running inside Herdr.
# SessionStart stdout is added to Claude's context. Silent outside Herdr.
[ "${HERDR_ENV:-}" = "1" ] || exit 0
cat <<EOF
You are running inside Herdr, a tmux-like terminal workspace manager for coding agents (pane ${HERDR_PANE_ID:-unknown}, tab ${HERDR_TAB_ID:-unknown}, workspace ${HERDR_WORKSPACE_ID:-unknown}).
- A background 'herdr server' keeps workspaces, tabs, panes and agents alive; the 'herdr' client only attaches to it.
- Detach without stopping anything: Ctrl+B then q. Reattach: run 'herdr'. Keybinding help: Ctrl+B then ?.
- Destructive: 'herdr server stop' ends everything; Ctrl+B Shift+D closes a workspace; Ctrl+B Shift+X closes a tab.
- For the CLI (inspect or control panes, tabs, other agents), run 'herdr --skill' first, and only act on Herdr when the user asks.
EOF
