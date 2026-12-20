#!/bin/sh
# corpus-hygiene-test.sh — two rows the gate runs before the corpus:
#   [root-refused]      tools/lobo-corpus refuses root by name, before it
#                       reads the toolchain; an unprivileged uid passes that
#                       check. A stand-in `id` on PATH answers the uid, so
#                       the row needs no root.
#   [failed-row-clean]  a corpus row that fails leaves `git status` as it
#                       found it: tests/shell/quit_drains.lu is made to fail
#                       (LOBO_BIN names a binary that does not exist) and the
#                       untracked set must be unchanged afterwards.
# Every row runs; the exit is 1 if any failed.
set -u
cd "$(dirname "$0")/.." || exit 2
scratch="target/corpus-hygiene.$$"
rm -rf "$scratch"
mkdir -p "$scratch/root" "$scratch/user" "$scratch/empty" || exit 2
trap 'rm -rf "$scratch"' EXIT
red=0
say() { echo "corpus-hygiene: $1"; }
fail() {
    echo "corpus-hygiene: FAILED — [$1] $2" >&2
    red=$((red + 1))
}

printf '#!/bin/sh\n[ "${1:-}" = -u ] && { echo 0; exit 0; }\necho "stand-in id: unexpected $*" >&2; exit 2\n' > "$scratch/root/id"
printf '#!/bin/sh\n[ "${1:-}" = -u ] && { echo 1000; exit 0; }\necho "stand-in id: unexpected $*" >&2; exit 2\n' > "$scratch/user/id"
chmod +x "$scratch/root/id" "$scratch/user/id"

# [root-refused]: as "root" the runner stops at once, naming why; the toolchain
# (here deliberately absent) is never read
out=$(PATH="$scratch/root:$PATH" WOLF_BIN=/nonexistent/wolf LUPIN_BIN=/nonexistent/lupin \
    tools/lobo-corpus "$scratch/empty" 2>&1)
rc=$?
case "$out" in
*"corpus: REFUSED — running as root"*"drops its workers"*) root_named=1 ;;
*) root_named=0 ;;
esac
case "$out" in *"toolchain:"*) root_toolchain=1 ;; *) root_toolchain=0 ;; esac
# as an unprivileged uid the same call gets past that check to the toolchain
uout=$(PATH="$scratch/user:$PATH" WOLF_BIN=/nonexistent/wolf LUPIN_BIN=/nonexistent/lupin \
    tools/lobo-corpus "$scratch/empty" 2>&1)
case "$uout" in *"REFUSED — running as root"*) user_refused=1 ;; *) user_refused=0 ;; esac
case "$uout" in *"toolchain: REFUSED"*) user_toolchain=1 ;; *) user_toolchain=0 ;; esac
if [ "$rc" = 1 ] && [ "$root_named" = 1 ] && [ "$root_toolchain" = 0 ] &&
    [ "$user_refused" = 0 ] && [ "$user_toolchain" = 1 ]; then
    say "ok — [root-refused] uid 0 refused by name before the toolchain; uid 1000 passes the check"
else
    fail root-refused "exit $rc, named $root_named, toolchain read $root_toolchain; uid 1000 refused $user_refused, reached the toolchain $user_toolchain: $(printf '%s' "$out" | head -3 | tr '\n' ' ' | cut -c1-300)"
fi

# [failed-row-clean]: a failing row leaves no scratch in the tree
if git rev-parse --is-inside-work-tree > /dev/null 2>&1; then
    before=$(git status --porcelain --untracked-files=all)
    fout=$(LOBO_BIN="$PWD/$scratch/no-such-lobo" tools/lobo-corpus tests/shell/quit_drains.lu 2>&1)
    frc=$?
    after=$(git status --porcelain --untracked-files=all)
    lanes=0
    case "$fout" in *"corpus: FAILED — tests/shell/quit_drains.lu [native]"*) lanes=$((lanes + 1)) ;; esac
    case "$fout" in *"corpus: FAILED — tests/shell/quit_drains.lu [checked]"*) lanes=$((lanes + 1)) ;; esac
    if [ "$frc" != 1 ] || [ "$lanes" != 2 ]; then
        fail failed-row-clean "the row did not fail on both lanes (exit $frc, $lanes of 2): $(printf '%s' "$fout" | tail -3 | tr '\n' ' ' | cut -c1-300)"
    elif [ "$after" != "$before" ]; then
        fail failed-row-clean "the failed row left the tree changed: $(printf '%s\n' "$after" | head -6 | tr '\n' ' ')"
    else
        say "ok — [failed-row-clean] quit_drains failed on both lanes and git status is unchanged"
    fi
else
    fail failed-row-clean "not a git checkout: the row needs git status"
fi

say "$((2 - red))/2 rows"
[ "$red" = 0 ]
