#!/bin/sh
set -u

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)

compute_targets() {
    printf '%s\n' "$HOME/.claude/skills/session-mirror" "$HOME/.codex/skills/session-mirror" "$HOME/.pi/agent/skills/session-mirror" "$HOME/.hermes/skills/research/session-mirror"
    for parent in "$HOME"/.hermes/profiles/*/skills/research; do
        [ -d "$parent" ] && printf '%s/session-mirror\n' "$parent"
    done
}

targets=$(compute_targets)
printf 'Computed targets:\n%s\n' "$targets"
printf '%s\n' "$targets" | while IFS= read -r target; do
    parent=${target%/*}
    if [ ! -d "$parent" ]; then printf 'warning: missing parent, skipping %s\n' "$target" >&2; continue; fi
    if [ "${1-}" = "--uninstall" ]; then
        if [ -L "$target" ]; then
            destination=$(CDPATH= cd -- "$parent" && cd -- "$(readlink "$target")" 2>/dev/null && pwd -P) || destination=
            if [ "$destination" = "$ROOT" ]; then rm -- "$target"; else printf 'warning: foreign symlink, skipping %s\n' "$target" >&2; fi
        elif [ -e "$target" ]; then printf 'warning: not an owned symlink, skipping %s\n' "$target" >&2
        fi
    elif [ -L "$target" ]; then
        destination=$(CDPATH= cd -- "$parent" && cd -- "$(readlink "$target")" 2>/dev/null && pwd -P) || destination=
        if [ "$destination" = "$ROOT" ]; then printf 'already installed: %s\n' "$target"
        else printf 'warning: collision (foreign symlink), skipping %s\n' "$target" >&2; fi
    elif [ -e "$target" ]; then
        printf 'warning: collision, skipping %s\n' "$target" >&2
    else
        ln -s "$ROOT" "$target"
    fi
done
