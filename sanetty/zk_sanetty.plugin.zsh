() {
  emulate -LR zsh
  zmodload zsh/terminfo
  autoload -Uz add-zsh-hook __zk_sanetty__reset

  # If the terminal supports 256 colors, but not truecolor, load the nearcolor module
  if [[ ${terminfo[colors]} -eq 256 && $COLORTERM != (truecolor|24bit) ]]; then
    autoload -Uz is-at-least
    is-at-least '5.7.0' $ZSH_VERSION && zmodload zsh/nearcolor 2>/dev/null
  fi

  # Sanitize the tty settings once, then freeze them: after every command zsh restores the
  # frozen settings itself, so no stty process is needed per prompt. This must run here,
  # synchronously: zsh only records the new settings when a command finishes while ZLE is
  # inactive, which is not the case inside zsh-defer.
  #
  # Note that tty settings changed on purpose with stty (e.g. `stty -ixon`) are reverted too.
  # To keep such a change, unfreeze around it: `ttyctl -u; stty -ixon; ttyctl -f`.
  stty sane -imaxbel -brkint ixoff iutf8 >/dev/null 2>&1 </dev/tty
  ttyctl -f

  zsh-defer -1 __zk_sanetty__reset
  add-zsh-hook precmd __zk_sanetty__reset
}
