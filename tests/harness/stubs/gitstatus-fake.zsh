# Fake of the gitstatus API: logs every call and reports canned VCS_STATUS_* values.
zmodload zsh/datetime

gitstatus_start() {
  print -r -- "start $*" >> $ZK_TEST_ROOT/gitstatus.log
  [[ ! -e $ZK_TEST_ROOT/start_fails ]]  # Touch this file to make the start fail.
}
gitstatus_stop() { print -r -- "stop $*" >> $ZK_TEST_ROOT/gitstatus.log }
gitstatus_query() {
  print -r -- "query $*" >> $ZK_TEST_ROOT/gitstatus.log
  unset -m 'VCS_STATUS_*'
  local line
  if [[ -r $ZK_TEST_ROOT/vcs_status ]]; then
    while IFS= read -r line; do
      [[ $line == *=* ]] && typeset -g "VCS_STATUS_${line%%=*}=${line#*=}"
    done < $ZK_TEST_ROOT/vcs_status
  fi
  return 0
}
