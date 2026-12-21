() {
  emulate -LR zsh
  zmodload zsh/parameter
  zmodload -F zsh/datetime p:EPOCHSECONDS
  zmodload -F zsh/stat b:zstat
  autoload -Uz add-zsh-hook

  __zk_git__precmd() {
    emulate -LR zsh
    setopt local_options no_sh_word_split

    (( ${+functions[gitstatus_start]} )) || return 0

    typeset -g __zk_git__status=''

    () {
      local curdir="${PWD:A}"
      while [[ "$curdir" != "/" ]]; do        # Scan up the directory tree.
        [[ -d "$curdir/.git" || -f "$curdir/.git" ]] && break  # Stop once we find a git repo.
        curdir="${curdir:h}"                  # Go up one level.
      done
      if [[ ! -d "$curdir/.git" && ! -f "$curdir/.git" ]]; then  # Not a git repo.
        # Stop the daemon once no prompt has been shown in a repo for 10 minutes.
        (( __zk_git__last_active && EPOCHSECONDS > __zk_git__last_active + 600 )) && __zk_git__stop
        return 1
      fi

      # gitstatusd caches repos by path, so if a different repo now sits at a path it has
      # already seen, it keeps reporting the old repo's index. Detect that by remembering the
      # identity of each .git and restart the daemon when it changes.
      # See https://github.com/romkatv/gitstatus/issues/503
      local -A st
      if zstat -H st -- "$curdir/.git" 2>/dev/null; then
        local id="$st[device]:$st[inode]"
        if [[ -n ${__zk_git__gitdir_ids[$curdir]} && ${__zk_git__gitdir_ids[$curdir]} != $id ]]
        then
          __zk_git__stop
        fi
        __zk_git__gitdir_ids[$curdir]=$id
      fi
      return 0                                # It's a git repo.
    } && {
      # Leave __zk_git__last_active at 0 when the start fails so the next prompt retries it.
      if (( __zk_git__last_active == 0 )); then
        gitstatus_start -e -{s,u,c,d}-1 -m5000 MY || return 1
      fi
      __zk_git__last_active=$EPOCHSECONDS

      gitstatus_query 'MY'             || return 1
      [[ $VCS_STATUS_RESULT == ok-* ]] || return 0

      local -A styles
      local identifier

      zstyle -s :plugin:zk_git identifier identifier \
        && zstyle -a :plugin:zk_git styles styles \
        || {
          # If the styles are unset, we will assume the user doesn't want gitstatus, so we'll
          # stop it if it's running. This will happen when switching to zk minimal theme.
          __zk_git__stop
          return 1
        }

      local p=" $identifier"
      local where
      if [[ -n "$VCS_STATUS_LOCAL_BRANCH" ]]; then
        p+=' '
        where="$VCS_STATUS_LOCAL_BRANCH"
      elif [[ -n "$VCS_STATUS_TAG" ]]; then
        p+=" ${styles[WHERE_TAG]}"
        where="$VCS_STATUS_TAG"
      else
        p+=" ${styles[WHERE_COMMIT]}"
        where="${VCS_STATUS_COMMIT[1,8]}"
      fi
      (( $#where > 32 )) && where[13,-13]="…"
      p+="${where//\%/%%}"
      local s
      for s in {STASHES,NUM_{{,UN}STAG,UNTRACK,CONFLICT}ED,{,PUSH_}COMMITS_{BEHIND,AHEAD},ACTION}
      do
        local value="${(P)${:-VCS_STATUS_$s}}"
        [[ -n $value && $value != 0 ]] && p+=" ${styles[$s]}${value}%b%f"$'%{\e[0m%}'
      done
      if (( VCS_STATUS_HAS_UNTRACKED == -1
         || VCS_STATUS_HAS_UNSTAGED == -1
         || VCS_STATUS_HAS_CONFLICTED == -1 )); then
        p+=" ${styles[LARGE_REPO]}"
      fi

      __zk_git__status="$p"
    }
  }

  # Stops the daemon if it is running and forgets the repos it has seen.
  __zk_git__stop() {
    emulate -LR zsh
    if (( __zk_git__last_active != 0 && ${+functions[gitstatus_stop]} )); then
      gitstatus_stop MY
    fi
    __zk_git__last_active=0
    __zk_git__gitdir_ids=()
  }

  typeset -gi __zk_git__last_active=0
  typeset -gA __zk_git__gitdir_ids=()
  add-zsh-hook precmd __zk_git__precmd
}
