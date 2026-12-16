"""Compare all completed ABBA drives against the registered tolerance."""
import json
import math
from pathlib import Path
import statistics
import sys

root = Path(sys.argv[1])
trial = {}
for name in ('old-a', 'new-a', 'new-b', 'old-b'):
    path = root / name / 'reference-self'
    for phase in ('before', 'after'):
        settle = json.loads((path / f'settle-{phase}.json').read_text())
        assert (settle['target'], settle['after'], settle['ceiling_seconds'], settle['status']) == (0, 0, 120, 'settled'), settle
    rows = json.loads((path / 'measurements.json').read_text())
    expected = {(i, label) for i in range(5) for label in ('head', 'reference')}
    assert len(rows) == len(expected) and {(row['round'], row['name']) for row in rows} == expected
    assert all(row['keepalive_requests'] > 0 and math.isfinite(row['rate']) and row['rate'] > 0 for row in rows)
    by_label = {label: statistics.median(row['rate'] for row in rows if row['name'] == label)
                for label in ('head', 'reference')}
    assert min(by_label.values()) / max(by_label.values()) >= 0.9, (name, by_label)
    trial[name] = statistics.median(row['rate'] for row in rows)
    print(f'AB {name} drives={len(rows)} median-req/s={trial[name]:.3f} labels={by_label}', flush=True)
for treatment in ('old', 'new'):
    values = [trial[f'{treatment}-a'], trial[f'{treatment}-b']]
    spread = max(values) / min(values) - 1
    if spread > .05:
        raise SystemExit(f'AB uncalibrated: {treatment} repetition spread={spread:.4%}; no effect judged')
old = statistics.mean((trial['old-a'], trial['old-b']))
new = statistics.mean((trial['new-a'], trial['new-b']))
ratio = new / old
print(f'AB isolated/shared ratio={ratio:.5f}', flush=True)
if not .95 <= ratio <= 1.05:
    raise SystemExit('AB rejected: throughput moved more than 5% on the same binary')
print('AB same-build equivalence PASS (5% bound)')
