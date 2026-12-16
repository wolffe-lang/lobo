#!/usr/bin/env bash
set -euo pipefail
in=${1:?input directory required}
mkdir -p "$in"
old=60e9b34e2d1e96576226204c4cd8683f5d914a91
new=041c354a7ef83f1881378c147e76fd53eb233423
# The test-only commit is byte-identical to the full revert plant for
# both files under test, and is already an ancestor of this branch.
plant=649ecb05bb6af1dbf815a8af2564bc18c1d7a1c9
printf 'old %s\nnew %s\nplant %s\n' "$old" "$new" "$plant" > "$in/HEADS"
cp ci/proxy-recording/{run.sh,compare.py,REQUIRE} "$in/"
while read -r name ref; do
    git archive --format=tar.gz -o "$in/$name.tar.gz" "$ref"
done < "$in/HEADS"

test -n "${GH_TOKEN:-}" || { printf 'Missing WOLF_CI_TOKEN for the pinned compiler asset\n' >&2; exit 1; }
wolf=wolf-0.2.42-x86_64-unknown-linux-gnu.tar.gz
gh release download v0.2.42 --repo wolffe-lang/wolf-lang --pattern "$wolf" --dir "$in"
nginx=nginx-1.30.4.tar.gz
tools/lobo-fetch "https://nginx.org/download/$nginx" "$in/$nginx"
(
    cd "$in"
    sha256sum --strict -c <<'SUMS'
6c4e02cefc1caf58b3fdf53364723ffac6d7be24c57ed6a739f7cf09271d179c  wolf-0.2.42-x86_64-unknown-linux-gnu.tar.gz
4261dc90e9e47c1c4041276e9aaa3d48ebe2e664f728e14fa95ae6c67d57a08b  nginx-1.30.4.tar.gz
SUMS
    sha256sum HEADS REQUIRE run.sh compare.py *.tar.gz > SHA256SUMS
)
