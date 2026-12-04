#!/bin/sh
# Print the selected row's captured stdout without changing its verdict.
corpus_output() {
    [ -n "$1" ] && [ "$1" = "$2" ] || return 0
    printf 'corpus: output %s [%s]:\n' "$2" "$3"
    printf '%s' "$4" | jq -j '.stdout_inline // ""'
}
