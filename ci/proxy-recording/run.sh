#!/usr/bin/env bash
set -euo pipefail
in=$(realpath "${1:?input directory required}")
out=$(realpath "${2:?output directory required}")
exec > "$out/run.log" 2>&1
printf 'RECORD repo=wolffe-lang/lobo\n'
cd "$in"
sha256sum --strict -c SHA256SUMS
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]]
uid=$(id -u)
gid=$(id -g)
[[ $uid != 0 ]] || { printf 'REFUSED: requires a non-root runner with the existing hosted Linux sudo/unshare capability\n'; exit 2; }
command -v ab cc make >/dev/null
outside=$(readlink /proc/self/ns/net)
run=$(mktemp -d "$out/l176.XXXXXX")
export HOME="$run/home" SHELL=/bin/sh TMPDIR="$run/tmp" LC_ALL=C.UTF-8 WOLF_LD=cc
unset WOLF_MIDEND WOLF_RT LD_PRELOAD GITHUB_ACTIONS
mkdir -p "$HOME" "$TMPDIR" "$run/oracle"

python3 -I - "$in" <<'PY'
from pathlib import Path
import sys, tarfile
root = Path(sys.argv[1])
for line in (root/'HEADS').read_text().splitlines():
    stem, expected = line.split()
    with tarfile.open(root/f'{stem}.tar.gz') as archive:
        if archive.pax_headers.get('comment') != expected:
            raise SystemExit(f'{stem}: wrong source commit')
    print(f'SOURCE {stem} {expected}', flush=True)
PY
for name in old new plant; do
    mkdir -p "$run/$name/target"
    tar -xzf "$in/$name.tar.gz" -C "$run/$name"
done
wolf=wolf-0.2.42-x86_64-unknown-linux-gnu
tar -xzf "$in/$wolf.tar.gz" -C "$run"
export WOLF_BIN="$run/$wolf/wolf" WOLF_STD="$run/$wolf/std"
stamp=$("$WOLF_BIN" --version)
[[ ${stamp%%$'\n'*} == 'wolf 0.2.42 (wolfgang, pin 95e4053)' ]]
[[ $(< "$WOLF_STD/STD-REV") == d58f9e1ce3af39b65a1502db21c7e6656b9f2b64 ]]
binary="$run/bench-lobo"
(cd "$run/new" && "$WOLF_BIN" build --release --deny-warnings ./src/main.lu -o "$binary")
printf 'BUILD same candidate release PASS\n'
sha256sum "$binary"

# Build the pinned oracle exactly as documented. Its internals are not
# used in the comparison; only its version and HTTP responses matter.
tar -xzf "$in/nginx-1.30.4.tar.gz" -C "$run/oracle"
ngroot="$run/oracle/nginx-1.30.4"
(cd "$ngroot" && ./configure --without-http_rewrite_module --without-http_gzip_module --with-http_ssl_module && make -j2) > "$run/oracle-build.log" 2>&1
nginx="$ngroot/objs/nginx"
[[ $("$nginx" -v 2>&1) == 'nginx version: nginx/1.30.4' ]]
printf 'BUILD pinned nginx oracle PASS\n'

# The Linux guard plant requires no macOS leg and never launches a drive.
for name in new plant; do
    rc=0
    (cd "$run/$name" && python3 -I tests/rig/proxy_throughput/measure.py --self-test) > "$run/$name-unit.log" 2>&1 || rc=$?
    printf 'UNIT %s exit=%s\n' "$name" "$rc"
    if [[ $name == new ]]; then
        [[ $rc == 0 ]]
    else
        [[ $rc == 1 ]]
        python3 -I - "$run/$name-unit.log" <<'PY'
from pathlib import Path
import re, sys
text = Path(sys.argv[1]).read_text()
want = {'test_host_tcp_namespace_is_refused', 'test_private_tcp_namespace_is_recorded', 'test_privileged_tcp_measurement_is_refused'}
assert set(re.findall(r'^ERROR: (\w+) ', text, re.M)) == want
assert len(re.findall(r'^ERROR: ', text, re.M)) == len(want) and not re.search(r'^FAIL: ', text, re.M)
assert text.count("NameError: name 'require_private_namespace' is not defined") == len(want)
print('PLANT-SET exact: three Linux namespace guards')
PY
    fi
done

printf 'HOST netns=%s cpus=%s\n' "$outside" "$(taskset -pc $$ | cut -d: -f2-)"

# Witness the real entry's guard against starting from the host network.
# This must refuse before the measurement prints any drive or shape.
rc=0
python3 -I "$run/new/tests/rig/proxy_throughput/measure.py" \
    --outside-netns "$outside" --control-only "$nginx" "$binary" "$binary" "$run/guard" \
    > "$run/guard.log" 2>&1 || rc=$?
[[ $rc == 1 ]]
grep -Fxq 'lobo-proxy-throughput: FAILED — [tcp-settle] still in the host network namespace' "$run/guard.log"
if grep -qE 'lobo-proxy-throughput: (drive |shape )' "$run/guard.log"; then exit 1; fi
printf 'GUARD host namespace refused before measurement\n'

# Only enter the new namespace after the binary is built. The old setup
# uses this runner's namespace, which must itself settle under the old
# rules. An unavailable or noisy baseline is not a successful A/B.
run_old() {
    GITHUB_ACTIONS=true python3 -I "$run/old/tests/rig/proxy_throughput/measure.py" \
        --control-only "$nginx" "$binary" "$binary" "$run/$1"
}
run_new() {
    sudo -n /usr/bin/unshare --net -- /bin/sh -c '
        set -eu
        uid=$1 gid=$2 outside=$3 home=$4 temp=$5 measure=$6
        shift 6
        [ "$(/usr/bin/readlink /proc/self/ns/net)" != "$outside" ]
        /usr/sbin/ip link set dev lo up
        exec /usr/bin/setpriv --reuid="$uid" --regid="$gid" --clear-groups --no-new-privs \
            /usr/bin/env -i PATH=/usr/bin:/bin HOME="$home" SHELL=/bin/sh TMPDIR="$temp" \
            LANG=C.UTF-8 GITHUB_ACTIONS=true /usr/bin/python3 -I "$measure" \
            --outside-netns "$outside" --control-only "$@"
    ' sh "$uid" "$gid" "$outside" "$HOME" "$TMPDIR" "$run/new/tests/rig/proxy_throughput/measure.py" \
        "$nginx" "$binary" "$binary" "$run/$1"
}
# Finish every arm even if a shared-namespace settle fails. Keep the
# verdict red and retain unpaired evidence rather than guessing a ratio.
unpaired=0
for tag in old-a new-a new-b old-b; do
    rc=0
    if [[ $tag == old-* ]]; then
        run_old "$tag" || rc=$?
    else
        run_new "$tag" || rc=$?
    fi
    printf 'END %s exit=%s\n' "$tag" "$rc"
    if [[ $rc != 0 ]]; then unpaired=1; fi
done
if [[ $unpaired != 0 ]]; then
    printf 'AB UNPAIRED: an arm failed; no equivalence verdict\n'
    exit 1
fi
python3 -I "$in/compare.py" "$run"
while IFS= read -r line; do
    if ! grep -Fxq -- "$line" "$out/run.log"; then
        printf 'MISSING: %s\n' "$line" >&2
        exit 1
    fi
done < "$in/REQUIRE"
