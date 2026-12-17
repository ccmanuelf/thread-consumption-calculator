#!/usr/bin/env bash
# PreToolUse hook: the push check (CLAUDE.md › Where the agent stops). Its aim: a push never deletes a remote branch.
# Reads the hook's JSON on stdin. Exit 0 lets the call run; exit 2 blocks it and sends the reason back.
# It reads the command as text: it drops quotes and backslashes, cuts the command at ; & | ( ) { } ! ` and new
# lines, and checks every git command in each piece. A `git push` (or git-push) is blocked when:
#   - it uses --delete, --mirror or --prune, or a shortened form of them (git takes --dele, --mirr, --pru), or a short
#     option holding d (-d, -ud);
#   - one of its words starts with a colon (:x, +:x) or holds a glob (* ? [ ]);
#   - the command holds $, a backtick, a backslash or a brace expansion ({a,b}, {a..b}), so the push cannot be read;
#   - git's options set an alias or a push, mirror or url setting (-c, --config-env), or the command sets GIT_CONFIG_*;
#   - it stands where a shell runs it (first, or behind rtk, sudo, env, nice, timeout, nohup, time, command, exec,
#     stdbuf, caffeinate, sh -c, bash -c, eval, if, then, do, else, assignments, redirections) and names no remote and
#     branch, so it would follow settings this check cannot see; or it stands behind xargs or parallel, which add words.
# Also blocked: `git config` setting an alias or a push, mirror or url setting; git send-pack; text piped into a shell
# by a command that mentions a push; any `gh api` call with the DELETE method; a GraphQL deleteRef.
# A merged branch is deleted by `gh pr merge --delete-branch`, which this check leaves alone.
# Not read, so the agent never writes them: a push from a script file, a make target, a test or any program other than
# git; a git alias already in a git config file (`git p` where p means push); git's autocorrect running a mistyped
# command; a push behind a wrapper not listed above that names no branch. It errs toward blocking: a separator inside
# quotes (a commit message holding "x; git push origin :y"), or a mention of a push in another program's words (echo,
# grep), can block a harmless command. The words of a git command that is not a push (a commit message) are not read.
# Written for the bash a Mac ships (3.2).
set -uo pipefail
input="$(cat)"
block() { echo "Push check: $1. A push never deletes a remote branch; push with git push -u origin <branch>, named \
plainly, and a merged branch goes with gh pr merge --delete-branch." >&2; exit 2; }

if ! command -v jq >/dev/null 2>&1; then
  [[ $input == *push* || $input == *DELETE* || $input == *elete* || $input == *send-pack* ]] &&
    block "jq is missing, so the command cannot be checked"
  exit 0
fi
tool="$(jq -r '.tool_name // ""' <<< "$input")" || { [[ $input == *push* ]] && block "unreadable hook input"; exit 0; }
[ "$tool" = Bash ] || exit 0
cmd="$(jq -r '.tool_input.command // ""' <<< "$input")"

# Through the API: any DELETE call, and a GraphQL deleteRef.
gh_api='(^|[^[:alnum:]_.-])gh([[:space:]].*)?[[:space:]]api([[:space:]]|$)'
del_method='-[A-Za-z]*X[[:space:]=]*["'"'"']?delete|--method[[:space:]=]*["'"'"']?delete'
shopt -s nocasematch
if [[ $cmd =~ $gh_api ]]; then
  [[ $cmd =~ $del_method ]] && block "a DELETE call through gh api"
  [[ $cmd =~ deleteref ]] && block "a deleteRef call through gh api"
fi
shopt -u nocasematch

# Text piped into a shell, from a command that mentions a push.
to_shell='[|][[:space:]]*(sudo[[:space:]]+)?([^[:space:]]*/)?(ba|z|da|k|fi)?sh([[:space:]]|$)'
[[ $cmd == *push* && $cmd =~ $to_shell ]] && block "a command that mentions a push and pipes text into a shell"

# A command whose words are built at run time cannot be read.
dynamic=""
brace='\{[^[:space:]{}]*(,|\.\.)[^[:space:]{}]*\}'
built='[$`\\]'
[[ $cmd =~ $built ]] && dynamic="the command holds \$, a backtick or a backslash"
[[ $cmd =~ $brace ]] && dynamic="the command holds a brace expansion"
config_env=""
[[ $cmd == *GIT_CONFIG* ]] && config_env=1
glob='[][*?]'
assign='^[A-Za-z_][A-Za-z0-9_]*='
number='^[0-9.]+[smhd]?$'

is_prefix() { # is_prefix <word> <name...>: the word is a start of one of the names (git takes shortened options)
  local w="$1" name; shift
  [ -n "$w" ] || return 1
  for name in "$@"; do [ "${name#"$w"}" != "$name" ] && return 0; done
  return 1
}
config_key() { # a setting that changes what a push does: an alias, or a push, mirror or url setting
  local key="${1%%=*}" bad=""
  shopt -s nocasematch
  [[ $key =~ ^alias\. || $key =~ ^url\. || $key =~ \.(push|pushurl|mirror)$ ]] && bad=1
  shopt -u nocasematch
  [ -z "$bad" ] || block "a git setting, $key, that changes what a push does"
}
wrapper() { # a word that can stand before a command: a wrapper, a shell keyword, an assignment or a redirection
  case "${1##*/}" in
    rtk | proxy | sudo | env | nice | timeout | nohup | time | command | exec | stdbuf | caffeinate | xargs | \
    parallel | sh | bash | zsh | dash | ksh | eval | if | then | do | else | elif | while | until | '>') return 0 ;;
  esac
  [[ $1 =~ $assign ]]
}

check_push() { # check_push <index of the first word after push> <at a command position: 1 or empty> <behind xargs>
  local k="$1" at="$2" adds="$3" w name pre count=0 value="" plain=""
  [ -n "$dynamic" ] && block "a git push where $dynamic, so the push cannot be read"
  [ -n "$config_env" ] && block "a git push in a command that sets GIT_CONFIG_*"
  [ -n "$adds" ] && block "a git push behind xargs or parallel, which add words to it"
  while [ "$k" -lt "$n" ]; do
    w="${words[$k]}"
    k=$((k + 1))
    case "$w" in
      :* | +:*) block "git push $w names a branch with nothing before the colon, which deletes it" ;;
    esac
    [[ $w =~ $glob ]] && block "git push $w holds a glob, so its branches cannot be read"
    if [ -n "$value" ]; then value=""; continue; fi # an option's value, or a redirection's file: checked, not counted
    if [ -z "$plain" ]; then
      case "$w" in
        '>') value=1; continue ;;
        --) plain=1; continue ;;
        --*)
          name="${w#--}"; name="${name%%=*}"
          is_prefix "$name" delete mirror prune && block "git push $w (git reads it as --delete, --mirror or --prune)"
          if [ "$w" = "--$name" ] && [ ${#name} -ge 2 ] &&
             is_prefix "$name" push-option repo receive-pack exec recurse-submodules; then value=1; fi
          continue ;;
        -?*)
          pre="${w#-}"; pre="${pre%%o*}"
          [[ $pre == *d* ]] && block "git push $w (-d deletes)"
          [[ $w =~ o$ ]] && value=1
          continue ;;
      esac
    fi
    count=$((count + 1))
  done
  if [ -n "$at" ] && [ "$count" -lt 2 ]; then block "a git push that names no remote and branch"; fi
  return 0
}

check_git() { # check_git <index of the word after git> <at> <adds>; prints an index to go on from, or nothing
  local j="$1" w a
  while [ "$j" -lt "$n" ]; do
    w="${words[$j]}"
    case "$w" in
      '>') j=$((j + 2)); continue ;;
      -c | --config-env) config_key "${words[$((j + 1))]:-}"; j=$((j + 2)); continue ;;
      -C | --git-dir | --work-tree | --namespace | --super-prefix | --attr-source) j=$((j + 2)); continue ;;
      --config-env=*) config_key "${w#--config-env=}"; j=$((j + 1)); continue ;;
      -c?*) config_key "${w#-c}"; j=$((j + 1)); continue ;;
      -*) j=$((j + 1)); continue ;;
    esac
    case "${w##*/}" in
      push) check_push $((j + 1)) "$2" "$3" ;;
      send-pack) block "git send-pack (a push without push's checks)" ;;
      config) a=$((j + 1))
        while [ "$a" -lt "$n" ]; do config_key "${words[$a]}"; a=$((a + 1)); done ;;
      git | git-push | git-send-pack) echo "$j" ;;
    esac
    return 0
  done
  return 0
}

# Drop quotes and backslashes; mark redirections; cut the command into pieces at separators.
norm="$(printf '%s\n' "$cmd" | tr -d "\"'\\\\" |
  sed -E 's/[0-9]*[<>]&[0-9]*-?/ /g; s/&>>?/ > /g; s/[0-9]*(>>|>[|]|<<<|<<|<>|>|<)/ > /g' |
  tr ';&|(){}!`' '\n\n\n\n\n\n\n\n\n')"

while IFS= read -r piece || [ -n "$piece" ]; do
  words=()
  read -r -a words <<< "$piece"
  n=${#words[@]}
  i=0
  at=1     # every word so far could stand before a command
  adds=""  # xargs or parallel stands before
  while [ "$i" -lt "$n" ]; do
    w="${words[$i]}"
    case "${w##*/}" in
      git)
        next="$(check_git $((i + 1)) "$at" "$adds")" || exit 2
        if [ -n "$next" ]; then i="$next"; continue; fi
        [ -n "$at" ] && break ;; # the rest of the piece is that git command's own words: a message, a pattern
      git-push) check_push $((i + 1)) "$at" "$adds"; [ -n "$at" ] && break ;;
      git-send-pack | send-pack) [ -n "$at" ] && block "git send-pack (a push without push's checks)" ;;
      xargs | parallel) [ -n "$at" ] && adds=1 ;;
    esac
    # A word keeps the command position if it can stand before a command, or is an option or an option's value.
    if [ -n "$at" ] && ! wrapper "$w" && [[ $w != -* ]] && ! [[ $w =~ $number ]]; then
      prev="${words[$((i > 0 ? i - 1 : 0))]}"
      if [ "$i" -eq 0 ] || [[ $prev != -* ]] || [[ $prev == --*=* ]]; then at=""; fi
    fi
    i=$((i + 1))
  done
done <<< "$norm"
exit 0
