autoload -Uz add-zle-hook-widget
typeset -gi __zk_test__ready=0 __zk_test__dumps=0
__zk_test__ready_hook() { emulate -L zsh; print -n "\e]9999;ready;$(( ++__zk_test__ready ))\a" }
__zk_test__dump() {
  emulate -L zsh
  print -rn -- "$CURSOR"$'\0'"$BUFFER" >| $ZK_TEST_DUMP
  print -n "\e]9999;dump;$(( ++__zk_test__dumps ))\a"
}
zle -N __zk_test__ready_hook
zle -N __zk_test__dump
add-zle-hook-widget line-init __zk_test__ready_hook
bindkey -M main '\e[9999~' __zk_test__dump
