#!/usr/bin/env bash
# Publish board previews for a pull request and keep one PR comment up to date.
#   publish-pr-previews.sh <pr-number> <head-sha> <preview-dir>
# Needs GH_TOKEN (contents: write, pull-requests: write) and GITHUB_REPOSITORY.
#
# A private repo's PR comment can't embed an uploaded artifact, so the files go to
# the `ci-previews` branch under pr-<n>/<sha>/ (older shas of that PR are removed)
# and the comment links them. GitHub serves them to anyone who can see the repo.
set -euo pipefail
pr=$1 sha=${2:0:7} src=$(realpath "$3")
repo=$GITHUB_REPOSITORY
server=${GITHUB_SERVER_URL:-https://github.com}
branch=ci-previews
dir="pr-$pr/$sha"
marker="<!-- kicad-board-previews -->"
git_bot=(git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com")

for attempt in 1 2 3; do
  work=$(mktemp -d)
  if git ls-remote --exit-code --heads origin "$branch" >/dev/null; then
    git fetch -q --depth=1 origin "$branch"
    git worktree add -q --detach "$work" FETCH_HEAD
  else
    git worktree add -q --detach "$work" HEAD
    git -C "$work" checkout -q --orphan "$branch"
    git -C "$work" rm -rqf .
    printf '# CI board previews\n\nWritten by .github/scripts/publish-pr-previews.sh. Safe to delete.\n' > "$work/README.md"
  fi
  rm -rf "${work:?}/pr-$pr"
  mkdir -p "$work/$dir"
  cp "$src"/* "$work/$dir/"
  git -C "$work" add -A
  "${git_bot[@]}" -C "$work" commit -qm "Board previews for PR #$pr at $sha"
  if git -C "$work" push -q origin "HEAD:refs/heads/$branch"; then
    git worktree remove --force "$work"
    break
  fi
  git worktree remove --force "$work"
  [ "$attempt" = 3 ] && { echo "push to $branch failed" >&2; exit 1; }
  sleep $((attempt * 5))  # another PR's run pushed first; retry on top of it
done

raw="$server/$repo/raw/$branch/$dir"
blob="$server/$repo/blob/$branch/$dir"
body="$marker
### Board previews for \`$sha\`

| | Front | Back |
|---|---|---|
| **3D** | ![3D front]($raw/3d-front.png) | ![3D back]($raw/3d-back.png) |
| **Layout** | ![Layout front]($raw/layout-front.png) | ![Layout back]($raw/layout-back.png) |

📄 [Schematic PDF]($blob/schematic.pdf) · full set in this run's \`board-previews\` artifact"

id=$(gh api "repos/$repo/issues/$pr/comments" --paginate \
  --jq ".[] | select(.user.login == \"github-actions[bot]\" and (.body | contains(\"$marker\"))) | .id" | head -n1)
if [ -n "$id" ]; then
  gh api -X PATCH "repos/$repo/issues/comments/$id" -f body="$body" >/dev/null
else
  gh api -X POST "repos/$repo/issues/$pr/comments" -f body="$body" >/dev/null
fi
echo "previews published to $branch/$dir"
