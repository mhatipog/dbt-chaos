"""Finite-world evidence acquisition experiment; integer cents, standard library only.
Synthetic counterfactual worlds, not estimated production probabilities.
Run: python evidence_frontier.py (or --self-test).
"""
import argparse
import itertools
import json
import sqlite3

KEYS = ('A', 'B', 'C', 'D', 'E', 'F')
# Operational records are identical in every world. A hidden correction can
# either be zero or the specified signed amount at each payment key.
OBSERVED = (10000,) * len(KEYS)
DELTAS = (2000, -2000, 1000, -1000, 3000, -3000)
WORLDS = tuple(tuple(x + d*b for x,d,b in zip(OBSERVED, DELTAS, bits))
               for bits in itertools.product((0,1), repeat=len(KEYS)))
# Costs are abstract units, not currency or measured provider cost.
FEEDS = {'journal_copy': (1, ()), 'bank_total': (2, (KEYS,)),
         'bank_ab': (2, (KEYS[:2],)), 'bank_cd': (2, (KEYS[2:4],)),
         'bank_ef': (2, (KEYS[4:],))}
FEEDS.update({'receipt_'+k: (3, ((k,),)) for k in KEYS})


def sql_metrics(values, groups):
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE payments (id TEXT PRIMARY KEY, cents INTEGER NOT NULL CHECK(cents >= 0))')
        db.executemany('INSERT INTO payments VALUES (?, ?)', zip(KEYS, values))
        return tuple(db.execute('SELECT SUM(cents) FROM payments WHERE id IN ('+
                     ','.join('?' for _ in group)+')', group).fetchone()[0] for group in groups)


def build_signatures():
    # Only hypothetical trusted bank/receipt measurements vary by world.
    # The correlated journal simply repeats the same operational report.
    return {name: tuple(OBSERVED if name == 'journal_copy' else sql_metrics(w, groups)
                        for w in WORLDS) for name, (_,groups) in FEEDS.items()}


def score(names, signatures, targets):
    classes = {}
    for i, w in enumerate(WORLDS):
        classes.setdefault(tuple(signatures[n][i] for n in names), []).append(w)
    exact = 0
    total_width = 0
    witnesses = []
    for members in classes.values():
        for target in targets:
            vals = [sum(w[KEYS.index(k)] for k in target) for w in members]
            lo, hi = min(vals), max(vals)
            exact += len(members) * (lo == hi)
            total_width += len(members) * (hi-lo)
            if lo != hi and not witnesses:
                witnesses = [{'target': list(target), 'lower': lo, 'upper': hi,
                              'world_low': list(members[vals.index(lo)]),
                              'world_high': list(members[vals.index(hi)])}]
    denom = len(WORLDS)*len(targets)
    return {'feeds': list(names), 'cost': sum(FEEDS[n][0] for n in names),
            'exact': exact, 'denominator': denom, 'width_sum_cents': total_width,
            'classes': len(classes), 'ambiguity_witness': witnesses}


def frontier(signatures, targets):
    # Lexicographic: maximize exact releases, then minimize total interval width.
    names = tuple(FEEDS)
    best_at_cost = {}
    for bits in itertools.product((0,1), repeat=len(names)):
        result = score(tuple(n for n,b in zip(names,bits) if b), signatures, targets)
        c = result['cost']
        rank = (result['exact'], -result['width_sum_cents'])
        current = best_at_cost.get(c)
        if current is None or rank > (current['exact'], -current['width_sum_cents']):
            best_at_cost[c] = result
    result = []
    best = (-1, 0)
    for cost, row in sorted(best_at_cost.items()):
        rank = (row['exact'], -row['width_sum_cents'])
        if rank > best:
            result.append(row)
            best = rank
    return result


def run():
    sig = build_signatures()
    key_targets = tuple((k,) for k in KEYS)
    group_targets = (KEYS[:2], KEYS[2:4], KEYS[4:])
    return {'worlds': len(WORLDS), 'portfolios': 2**len(FEEDS),
            'assumptions': 'Uniform finite-world benchmark weights; trusted complete bank/receipt feeds; fixed correlated journal; abstract feed costs; no production probabilities.',
            'key_frontier': frontier(sig, key_targets),
            'group_frontier': frontier(sig, group_targets),
            'total_frontier': frontier(sig, (KEYS,)),
            'bank_only_keys': score(('bank_total',), sig, key_targets),
            'journal_only_keys': score(('journal_copy',), sig, key_targets),
            'no_evidence_keys': score((), sig, key_targets)}


def self_test(r):
    assert len(set(WORLDS)) == 64
    assert r['portfolios'] == 2048
    assert r['journal_only_keys']['exact'] == r['no_evidence_keys']['exact'] == 0
    assert r['journal_only_keys']['classes'] == 1
    assert r['total_frontier'][-1]['cost'] == 2
    assert r['group_frontier'][-1]['cost'] == 4
    # A bank total cannot resolve offsetting errors at individual keys.
    assert r['bank_only_keys']['exact'] < r['bank_only_keys']['denominator']
    for name in ('key_frontier','group_frontier','total_frontier'):
        f = r[name]
        assert f[-1]['exact'] == f[-1]['denominator']
        assert f[-1]['width_sum_cents'] == 0
        assert all(a['cost'] < b['cost'] and (a['exact'],-a['width_sum_cents']) < (b['exact'],-b['width_sum_cents']) for a,b in zip(f,f[1:]))
    # Counterexample witnesses really share the chosen evidence signature.
    sig = build_signatures()
    for row in r['key_frontier'] + r['group_frontier'] + r['total_frontier'] + [r['bank_only_keys']]:
        for w in row['ambiguity_witness']:
            a,b = (WORLDS.index(tuple(w[k])) for k in ('world_low','world_high'))
            assert all(sig[n][a] == sig[n][b] for n in row['feeds'])
            assert w['lower'] < w['upper']


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--self-test', action='store_true')
    args=p.parse_args()
    report=run()
    if args.self_test:
        self_test(report)
    print(json.dumps(report, indent=2))
