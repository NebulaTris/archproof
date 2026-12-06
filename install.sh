#!/usr/bin/env sh
# Install the Archproof skill for every agent found on this machine (or the ones you name).
#   ./install.sh                 every agent found (and ~/.agents/skills)
#   ./install.sh codex pi        only these: claude codex pi opencode hermes cursor copilot kiro qoder windsurf agents
#   ./install.sh --project       into the current repo, for your whole team
exec sh "$(cd "$(dirname "$0")" && pwd)/skills/archproof/install.sh" "$@"
