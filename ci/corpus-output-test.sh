#!/bin/sh
set -eu
. tools/lib-corpus-output.sh
record='{"verdict":"exit(0)","stdout_inline":"first\nsecond\n"}'
want='corpus: output tests/shell/control_flood_e2e.lu [native]:
first
second'
actual=$(corpus_output tests/shell/control_flood_e2e.lu tests/shell/control_flood_e2e.lu native "$record")
[ "$actual" = "$want" ] || { echo 'selected passing output was not kept' >&2; exit 1; }
record='{"verdict":"trap(assert)","stdout_inline":"first\nFAILED — [row] broken\n"}'
actual=$(corpus_output tests/shell/control_flood_e2e.lu tests/shell/control_flood_e2e.lu checked "$record")
case "$actual" in *'first'*'FAILED — [row] broken'*) ;; *) echo 'selected failing output was not kept' >&2; exit 1;; esac
actual=$(corpus_output tests/shell/control_flood_e2e.lu tests/other.lu native "$record")
[ -z "$actual" ] || { echo 'unselected output was printed' >&2; exit 1; }
actual=$(corpus_output '' tests/shell/control_flood_e2e.lu native "$record")
[ -z "$actual" ] || { echo 'disabled output was printed' >&2; exit 1; }
echo 'corpus-output: pass and failure output selection ok'
