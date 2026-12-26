#!/usr/bin/env bash
# Run from the repository root. All Git and rsync calls are intercepted.
set -euo pipefail
script="$PWD/ljg-push/Tools/Push.sh"
root=$(mktemp -d)
export LJG_SOURCE="$root/source" LJG_REPO="$root/destination"
export LJG_BRANCH=dev LJG_ORIGIN=https://example.invalid/owner/repo
mkdir -p "$LJG_SOURCE/ljg-test" "$LJG_REPO/skills" "$LJG_REPO/.git"
touch "$LJG_SOURCE/ljg-test/SKILL.md"
echo ljg-test > "$LJG_REPO/README.md"
git() {
    echo "$*" >> "$root/git.log"
    case "$1" in
        remote) echo "$LJG_ORIGIN" ;;
        symbolic-ref) echo "$LJG_BRANCH" ;;
        --no-optional-locks) if [[ "${DIRTY:-0}" == 1 ]]; then echo ' M user.md'; fi ;;
        check-ref-format) : ;;
        ls-remote) return 1 ;;
        *) echo "unexpected git command: $*" >&2; return 77 ;;
    esac
}
rsync() {
    [[ "$*" == *--list-only* ]] && return 0
    [[ "$*" == *--dry-run* ]] || { echo "write attempt" >> "$root/git.log"; return 77; }
}
readonly -f git rsync
(source "$script" --dry-run ljg-test)
if grep -q ls-remote "$root/git.log"; then exit 1; fi
set +e
(DIRTY=1; source "$script" --publish ljg-test)
dirty_status=$?
(source "$script" --publish ljg-test)
remote_status=$?
set -e
[[ "$dirty_status" -ne 0 && "$remote_status" -ne 0 ]]
[[ $(grep -c ls-remote "$root/git.log") == 1 ]]
if grep -E '^(checkout|push |pull |reset|write attempt|add |commit )' "$root/git.log"; then exit 1; fi
echo "Preview and failed preflight checks passed; fixtures in $root"
