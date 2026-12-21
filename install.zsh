#!/usr/bin/env zsh
#
# Installs antidote and zk's ~/.zshrc and ~/.zsh_plugins.txt. Meant to be run as:
#
#   curl -sSL https://raw.githubusercontent.com/kugland/zk/master/install.zsh | zsh
#
# Existing files are moved aside to <name>.bak.<timestamp>, never deleted.

# Portable check (also works when the script is fed to sh or bash).
if [ -z "${ZSH_VERSION:-}" ]; then
  echo "Please run this script with zsh." >&2
  exit 1
fi

# Everything lives in a function, so a truncated download runs nothing.
main() {
  set -eu -o pipefail

  local repo_url="https://raw.githubusercontent.com/kugland/zk/master"
  local antidote_dir="${XDG_DATA_HOME:-$HOME/.local/share}/antidote"
  local timestamp tmp
  timestamp="$(date +%Y%m%d-%H%M%S)"
  tmp="$(mktemp -d "${TMPDIR:-/tmp}/zk-install.XXXXXX")"
  trap 'rm -rf -- "$tmp"' EXIT

  # Moves $1 aside to $1.bak.<timestamp>, if it exists.
  backup() {
    if [[ -e $1 || -L $1 ]]; then
      mv -- "$1" "$1.bak.$timestamp"
      echo "Backed up $1 to $1.bak.$timestamp"
    fi
  }

  # Download everything first, so a failure leaves the existing setup untouched.
  local new_antidote=""
  if [[ -d $antidote_dir/.git ]] && git -C "$antidote_dir" pull --ff-only --quiet </dev/null; then
    echo "Updated antidote in $antidote_dir"
  else
    new_antidote="$tmp/antidote"
    git clone --quiet --depth=1 "https://github.com/mattmc3/antidote.git" "$new_antidote" </dev/null
  fi
  local file
  for file in .zshrc .zsh_plugins.txt; do
    curl -fsSL -o "$tmp/$file" "$repo_url/$file" </dev/null
  done

  if [[ -n $new_antidote ]]; then
    backup "$antidote_dir"
    mkdir -p -- "${antidote_dir:h}"
    mv -- "$new_antidote" "$antidote_dir"
    echo "Installed antidote in $antidote_dir"
  fi
  for file in .zshrc .zsh_plugins.txt; do
    if ! cmp -s "$tmp/$file" "$HOME/$file" 2>/dev/null; then
      backup "$HOME/$file"
      mv -- "$tmp/$file" "$HOME/$file"
      echo "Installed ~/$file"
    fi
  done
  rm -rf -- "$tmp"
  trap - EXIT

  # When piped (curl ... | zsh), stdin is the exhausted script, so a plain `zsh` would exit at
  # once. Start the new shell on the terminal if there is one; it clones the plugins on startup.
  if { true </dev/tty; } 2>/dev/null; then
    echo "Starting zsh with the new configuration..."
    ZDOTDIR="$HOME" exec zsh --no-globalrcs -i </dev/tty
  fi
  # No terminal: run the startup files once so antidote clones the plugins now.
  echo "Cloning plugins..."
  ZDOTDIR="$HOME" zsh --no-globalrcs -i -c 'exit 0' </dev/null >/dev/null
  echo "Done. Open a new zsh session to use zk."
}

main "$@"
