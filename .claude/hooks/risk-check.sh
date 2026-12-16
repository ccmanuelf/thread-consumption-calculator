#!/usr/bin/env bash
# PreToolUse hook: the risk check before a merge (CLAUDE.md › Where the agent stops).
# Reads the hook's JSON on stdin. Exit 0 lets the call run; exit 2 blocks it and sends the reason back.
# A merge that passes goes ahead; one that changes a high-risk path is logged as high, and a large one as medium, in
# .git/risk-check.log (the owner's standing rule, 2026-12-04: CLAUDE.md › Where the agent stops).
# Covers `gh pr merge` written at a command position and the GitHub connector's merge and auto-merge tools; a merge
# through `gh api` is blocked. Not read: a merge inside `sh -c` or `eval`, or one built from variables.
# Needs gh (signed in) and jq; anything it cannot read, and a check that runs past its time limit, blocks the merge.
set -uo pipefail
input="$(cat)"
block() { echo "Risk check: $1. This merge is the owner's: stop and name the reason." >&2; exit 2; }

if ! command -v jq >/dev/null 2>&1; then
  [[ $input == *merge* ]] && block "jq is missing, so the merge cannot be checked"
  exit 0
fi
tool="$(jq -r '.tool_name // ""' <<< "$input")" || { [[ $input == *merge* ]] && block "unreadable hook input"; exit 0; }

case "$tool" in
  mcp__*github*__merge_pull_request | mcp__*github*__enable_pr_auto_merge)
    owner="$(jq -r '.tool_input.owner // ""' <<< "$input")"
    repo="$(jq -r '.tool_input.repo // ""' <<< "$input")"
    pr="$(jq -r '.tool_input.pullNumber // ""' <<< "$input")"
    slug="$owner/$repo"
    ;;
  Bash)
    cmd="$(jq -r '.tool_input.command // ""' <<< "$input")"
    # A merge through the API skips `gh pr merge`, so it is blocked outright; a read of the merge state is not.
    if [[ $cmd =~ gh[[:space:]].*api[[:space:]] ]]; then
      if [[ $cmd =~ mergePullRequest|enablePullRequestAutoMerge ]] ||
         { [[ $cmd =~ pulls/[^/[:space:]]+/merge ]] && [[ $cmd =~ (-X|--method)[[:space:]=]*[\"\']?(PUT|put) ]]; }; then
        block "merge through gh pr merge, not through the API"
      fi
    fi
    # `gh pr merge` at a command position (after a separator, assignments or a wrapper such as rtk, time, timeout or
    # sudo), so the phrase inside a quoted argument, a commit message for one, does not match.
    nl=$'\n'
    prefix='(([A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*|[0-9]*[<>]+[^[:space:]<>]+|(command|env|exec|nice|nohup|time|xargs|rtk|proxy|sudo)([[:space:]]+-[^[:space:]]*)*|timeout([[:space:]]+-[^[:space:]]*)*[[:space:]]+[0-9.]+[smhd]?)[[:space:]]+)*'
    flags='(-[^[:space:]]+([[:space:]]+[^-[:space:]][^[:space:]]*)?[[:space:]]+)*'
    re="(^|[;&|(${nl}])[[:space:]]*${prefix}([^[:space:]]*/)?gh[[:space:]]+${flags}pr[[:space:]]+${flags}merge([[:space:];&|)<>]|\$)"
    [[ $cmd =~ $re ]] || exit 0
    m="${BASH_REMATCH[0]}"
    # A plain help request merges nothing.
    help='^[[:space:]]*((rtk|proxy)[[:space:]]+)*gh[[:space:]]+pr[[:space:]]+merge[[:space:]]+(--help|-h)([[:space:]]+[0-9]?>[^[:space:]]+)*([[:space:]]*\|[[:space:]]*(head|less|more)[^;&|`$]*)?[[:space:]]*$'
    [[ $cmd =~ $help ]] && exit 0
    # The merge's own arguments: what follows the match, quoted text removed, up to the next separator.
    rest="${cmd#*"$m"}"
    [[ $m =~ [[:space:]]$ ]] || rest=""
    rest="$(sed -E -e "s/\"([^\"\\\\]|\\\\.)*\"/ /g" -e "s/'[^']*'/ /g" <<< "$rest" | head -n 1)"
    rest="${rest%%[;&|]*}"
    nums=()
    read -r -a words <<< "$rest"
    for w in ${words[@]+"${words[@]}"}; do [[ $w =~ ^[0-9]+$ ]] && nums+=("$w"); done
    if [[ $rest =~ github\.com/([^/[:space:]]+/[^/[:space:]]+)/pull/([0-9]+) ]]; then
      slug="${BASH_REMATCH[1]}"; pr="${BASH_REMATCH[2]}"
    else
      [ "${#nums[@]}" -eq 1 ] && pr="${nums[0]}" || pr=""
      if [[ $rest =~ (--repo|-R)[[:space:]=]+([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+) ]] ||
         [[ $cmd =~ gh[[:space:]]+(--repo|-R)[[:space:]=]+([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+) ]]; then
        slug="${BASH_REMATCH[2]}"
      else
        url="$(git remote get-url origin 2>/dev/null || true)"
        [[ $url =~ github\.com[:/]([^/]+/[^/]+)$ ]] && slug="${BASH_REMATCH[1]%.git}" || slug=""
      fi
    fi
    ;;
  *) exit 0 ;;
esac

[[ $pr =~ ^[0-9]+$ ]] || block "name the pull request by one number, so its risk can be read"
[[ $slug =~ ^[^/]+/[^/]+$ ]] || block "name the repository (--repo owner/name), so its risk can be read"

check() {
  meta="$(gh api "repos/$slug/pulls/$pr" 2>/dev/null)" || block "could not read pull request #$pr in $slug"
  files="$(gh api --paginate "repos/$slug/pulls/$pr/files" --jq '.[] | .filename, (.previous_filename // empty)' \
    2>/dev/null)" || block "could not read the files of #$pr"
  sha="$(jq -r '.head.sha' <<< "$meta")"
  body="$(jq -r '.body // ""' <<< "$meta")"
  body="${body//$'\r'/}"
  lines="$(jq -r '(.additions // 0) + (.deletions // 0)' <<< "$meta")"
  # Which runs count: for each workflow and event, only its newest run on the head, the one the latest event started
  # (an older run keeps the pull request as its event saw it, and re-running it does not change that): the run
  # itself, pending until it completes, and every check run GitHub lists for it, which is the latest attempt of each
  # job. A check from another app counts by its latest run of each name; one from GitHub Actions whose run is not
  # listed counts every time, as before.
  wruns="$(gh api --paginate "repos/$slug/actions/runs?head_sha=$sha" --jq '.workflow_runs[] |
    [.check_suite_id, .path, .event, .id,
     (if .status == "completed" then (.conclusion // "pending") else "pending" end)] | @tsv' 2>/dev/null)" \
    || block "could not read the workflow runs of #$pr"
  cruns="$(gh api --paginate "repos/$slug/commits/$sha/check-runs" \
    --jq '.check_runs[] | [.check_suite.id, .app.slug, .name, .id, (.conclusion // "pending")] | @tsv' 2>/dev/null)" \
    || block "could not read the checks of #$pr"
  runs="$( { awk '{ print "W\t" $0 }' <<< "$wruns"; awk '{ print "C\t" $0 }' <<< "$cruns"; } | awk -F'\t' '
    $1 == "W" && NF >= 6 { w = $3 SUBSEP $4; wf[$2] = w; run[$2] = $5
      if ($5 + 0 > newest[w] + 0) { newest[w] = $5; state[w] = $6 }
      next }
    $1 == "C" && NF >= 6 {
      if ($2 in wf) { if (run[$2] == newest[wf[$2]]) print $6; next }
      if ($3 == "github-actions") { print $6; next }
      key = $3 SUBSEP $4
      if (!(key in id) || $5 + 0 > id[key] + 0) { id[key] = $5; c[key] = $6 } }
    END { for (w in state) print state[w]; for (k in c) print c[k] }')"
  status="$(gh api "repos/$slug/commits/$sha/status" --jq '"\(.total_count) \(.state)"' 2>/dev/null)" \
    || block "could not read the commit status of #$pr"

  # High-risk paths no longer block (owner's standing rule, 2026-12-04); a merge that changes one is logged below.
  high='^\.github/|^\.claude/|(^|/)\.env|(^|/)(migrations?|migrate|alembic)/|auth|login|sign-?in|oauth|session|security|jwt|pay|billing|(^|/)(Dockerfile[^/]*|docker-compose[^/]*|compose\.ya?ml|render\.yaml|fly\.toml|vercel\.json|netlify\.toml|Procfile)$|(^|/)(package(-lock)?\.json|pnpm-lock\.yaml|yarn\.lock|requirements[^/]*\.(txt|in|lock)|pyproject\.toml|uv\.lock|poetry\.lock|renv\.lock|DESCRIPTION)$'
  hits="$(grep -iE "$high" <<< "$files" | sort -u)"
  nhits="$(grep -c . <<< "$hits" || true)"
  hit="$(head -5 <<< "$hits" | paste -sd ' ' -)"
  [ "$nhits" -le 5 ] || hit="$hit and $((nhits - 5)) more"
  # The same reading as the workflow's *Owner decisions closed* step (CLAUDE.md › Commands).
  grep -q '^## Decisions for the owner' <<< "$body" || block "high risk: the pull request body has no Decisions for the owner section"
  open="$(awk '/^[[:space:]]*(```|~~~)/{c=!c;next} c{next}
    /^## Decisions for the owner/{f=1;next} /^##? /{f=0}
    f && /^[[:space:]]*(>[[:space:]]*)*([-*+]|[0-9]+[.)])[[:space:]]+\[ \]/' <<< "$body" | wc -l)"
  [ "$open" -eq 0 ] || block "high risk: $open owner decision(s) open in the pull request body"
  [ -n "$cruns" ] || [ "${status%% *}" != 0 ] || block "high risk: no checks ran on $sha"
  bad="$(grep -vxE 'success|neutral|skipped' <<< "$runs" | grep -c . || true)"
  [ "$bad" -eq 0 ] || block "high risk: $bad check(s) not green on $sha"
  [ "${status%% *}" = 0 ] || [ "${status#* }" = success ] || block "high risk: commit status is ${status#* } on $sha"

  # Only a merge that goes ahead is logged.
  limit="${RISK_CHECK_MEDIUM_LINES:-400}"
  [[ $limit =~ ^[0-9]+$ ]] || limit=400
  gitdir="$(git rev-parse --git-common-dir 2>/dev/null)" || gitdir=""
  if [ -n "$gitdir" ] && [ -n "$hit" ]; then
    echo "$(date -u +%FT%TZ) $slug#$pr high: it changes $hit" >> "$gitdir/risk-check.log"
  fi
  if [ -n "$gitdir" ] && [[ $lines =~ ^[0-9]+$ ]] && [ "$lines" -gt "$limit" ]; then
    echo "$(date -u +%FT%TZ) $slug#$pr medium: $lines lines changed (over $limit)" >> "$gitdir/risk-check.log"
  fi
  exit 0
}

# Claude Code lets a call run when its hook runs past the hook's timeout (measured, 2.1.329), so the check keeps
# its own time limit, under the one in settings.json, and blocks when it is reached.
killtree() { local c; for c in $(pgrep -P "$1" 2>/dev/null); do killtree "$c"; done; kill "$1" 2>/dev/null; }
check &
child=$!
me=$$
( sleep "${RISK_CHECK_SECONDS:-45}" & s=$!; trap 'kill "$s" 2>/dev/null; exit 0' TERM; wait "$s"; kill -TERM "$me" ) \
  </dev/null >/dev/null 2>&1 &
dog=$!
trap 'killtree "$child"; echo "Risk check: the check timed out. This merge is the owner'"'"'s: stop and name the reason." >&2; exit 2' TERM
wait "$child"
rc=$?
kill "$dog" 2>/dev/null
exit "$rc"
