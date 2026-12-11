import csv, math, sys
from collections import defaultdict
path = sys.argv[1]
rows = list(csv.DictReader(open(path, encoding="utf-8")))
by = defaultdict(dict)
for r in rows:
    by[(r["policy"], r["condition"])][int(r["seed"])] = r["status"]

def wilson(k, n, z=1.96):
    p = k / n; den = 1 + z*z/n; c = (p + z*z/(2*n))/den
    h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/den
    return max(0, c-h), min(1, c+h)

def fisher_two_sided(a, b, c, d):
    # table [[a,b],[c,d]]
    n1, n2, m1 = a+b, c+d, a+c; N = n1+n2
    def p(x): return math.comb(n1, x)*math.comb(n2, m1-x)/math.comb(N, m1)
    p0 = p(a); lo = max(0, m1-n2); hi = min(n1, m1)
    return min(1.0, sum(p(x) for x in range(lo, hi+1) if p(x) <= p0*(1+1e-7)))

def mcnemar_exact(b, c):
    n = b + c
    if n == 0: return 1.0
    k = min(b, c)
    return min(1.0, 2*sum(math.comb(n, i) for i in range(0, k+1))/2**n)

seedsets = {k: frozenset(v) for k, v in by.items()}
print("distinct seed sets:", len(set(seedsets.values())), "n per key:", {len(v) for v in by.values()})
print("seed range:", min(min(s) for s in seedsets.values()), max(max(s) for s in seedsets.values()))
print()
print(f"{'policy':20s} {'cond':8s} k/n   rate   wilson95")
for (pol, cnd), d in by.items():
    k = sum(1 for s in d.values() if s == "success"); n = len(d)
    lo, hi = wilson(k, n)
    print(f"{pol:20s} {cnd:8s} {k}/{n} {100*k/n:5.1f}% ({100*lo:.1f}-{100*hi:.1f})")
print()
def cmp(p1, p2, cnd):
    d1, d2 = by[(p1, cnd)], by[(p2, cnd)]
    seeds = sorted(set(d1) & set(d2))
    s1 = [d1[s] == "success" for s in seeds]; s2 = [d2[s] == "success" for s in seeds]
    k1, k2, n = sum(s1), sum(s2), len(seeds)
    b = sum(1 for x, y in zip(s1, s2) if x and not y); c = sum(1 for x, y in zip(s1, s2) if y and not x)
    pf = fisher_two_sided(k1, n-k1, k2, n-k2)
    pm = mcnemar_exact(b, c)
    print(f"{p1:18s} vs {p2:18s} {cnd:8s}: {k1}/{n} vs {k2}/{n} diff {100*(k1-k2)/n:+5.1f}pp | Fisher p={pf:.2e} | paired discordant {b}/{c} McNemar exact p={pm:.2e}")
pairs = [("C_dagger","A_bc"),("C_dagger","A_bc_samedata"),("A_bc_samedata","A_bc"),("C_dagger","fuzzy_perceived"),
         ("C_dagger","oracle_fuzzy_lead"),("fuzzy_perceived","oracle_fuzzy_lead"),("fuzzy_perceived","A_bc"),("A_bc","oracle_fuzzy_plain")]
for cnd in ("clean","clutter"):
    for p1, p2 in pairs:
        if (p1, cnd) in by and (p2, cnd) in by:
            cmp(p1, p2, cnd)
