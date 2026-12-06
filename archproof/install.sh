#!/usr/bin/env sh
# Install Archproof for one or more coding agents by copying this folder into their skills folders.
#   ./install.sh                 every agent found on this machine (and ~/.agents/skills)
#   ./install.sh claude codex    only these: claude codex pi opencode hermes cursor agents
#   ./install.sh --project       into the current repo (.claude/skills, .agents/skills, .opencode/skills)
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
dest() {
  case "$1" in
    claude) echo "$HOME/.claude/skills" ;;
    codex) echo "$HOME/.codex/skills" ;;
    pi) echo "$HOME/.pi/agent/skills" ;;
    opencode) echo "${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills" ;;
    hermes) echo "${HERMES_HOME:-$HOME/.hermes}/skills" ;;
    cursor) echo "$HOME/.cursor/skills" ;;
    agents) echo "$HOME/.agents/skills" ;;
    *) echo "" ;;
  esac
}
copy() {
  mkdir -p "$1"
  rm -rf "$1/archproof.tmp" && cp -R "$SRC" "$1/archproof.tmp"
  rm -rf "$1/archproof" && mv "$1/archproof.tmp" "$1/archproof"
  echo "  installed: $1/archproof"
}
if [ "$1" = "--project" ]; then
  for d in .claude/skills .agents/skills .opencode/skills; do copy "$PWD/$d"; done
  exit 0
fi
TARGETS="$*"
if [ -z "$TARGETS" ]; then
  TARGETS="agents"
  [ -d "$HOME/.claude" ] && TARGETS="$TARGETS claude"
  [ -d "$HOME/.codex" ] && TARGETS="$TARGETS codex"
  [ -d "$HOME/.pi" ] && TARGETS="$TARGETS pi"
  [ -d "${XDG_CONFIG_HOME:-$HOME/.config}/opencode" ] && TARGETS="$TARGETS opencode"
  [ -d "${HERMES_HOME:-$HOME/.hermes}" ] && TARGETS="$TARGETS hermes"
  [ -d "$HOME/.cursor" ] && TARGETS="$TARGETS cursor"
fi
for t in $TARGETS; do
  d="$(dest "$t")"
  if [ -z "$d" ]; then echo "  unknown agent: $t (use claude codex pi opencode hermes cursor agents)"; continue; fi
  copy "$d"
done
echo "Restart your agent, then ask it to map a repo. Check the setup with: python3 <skills folder>/archproof/scripts/doctor.py"
