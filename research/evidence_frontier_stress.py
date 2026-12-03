"""Stress-test the evidence-frontier result under alternative bounded fault supports."""
import itertools
import evidence_frontier as e

def minimum_cost(signatures, targets):
    names = tuple(e.FEEDS)
    best = None
    for bits in itertools.product((0,1), repeat=len(names)):
        fs = tuple(n for n,b in zip(names,bits) if b)
        cost = sum(e.FEEDS[n][0] for n in fs)
        if best and cost >= best[0]:
            continue
        classes = {}
        for i,w in enumerate(e.WORLDS):
            s = tuple(signatures[n][i] for n in fs)
            t = tuple(sum(w[e.KEYS.index(k)] for k in g) for g in targets)
            if s in classes and classes[s] != t:
                break
            classes[s] = t
        else:
            best = (cost,fs)
    return best

def main():
    original = e.WORLDS
    try:
        scenarios = [
            ('original',e.DELTAS,(0,1),(13,4,2)),
            ('equal deltas',(2000,-2000,2000,-2000,2000,-2000),(0,1),(15,6,2)),
            ('three levels',e.DELTAS,(0,1,2),(13,6,2)),
        ]
        for name,deltas,levels,expected in scenarios:
            e.WORLDS = tuple(tuple(x+d*b for x,d,b in zip(e.OBSERVED,deltas,bits))
                             for bits in itertools.product(levels,repeat=len(e.KEYS)))
            sig = e.build_signatures()
            targets = ([(k,) for k in e.KEYS], [e.KEYS[:2],e.KEYS[2:4],e.KEYS[4:]], [e.KEYS])
            result = tuple(minimum_cost(sig,t) for t in targets)
            assert tuple(r[0] for r in result) == expected
            print(name,len(e.WORLDS),result)
    finally:
        e.WORLDS = original

if __name__ == '__main__':
    main()
