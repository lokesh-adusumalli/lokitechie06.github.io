"""Stop a bad update. Compares the rebuilt data with the version now on the site."""
import glob, json, os, subprocess, sys
from common import OUT, load

bad, notes = [], []


def before(name):
    p = subprocess.run(["git", "show", f"HEAD:us-job-map/d/{name}"], cwd=os.path.dirname(os.path.abspath(__file__)), capture_output=True)
    return json.loads(p.stdout) if p.returncode == 0 else None


def near(what, new, old, low, high):
    r = new / old if old else 1
    notes.append(f"| {what} | {old:,} | {new:,} | {(r - 1) * 100:+.1f}% |")
    if not low <= r <= high:
        bad.append(f"{what} went from {old:,} to {new:,}")


def rows(names):
    return [r for n in names for r in (load(os.path.basename(n)))]


for f in glob.glob(OUT + "*.json"):
    try:
        if not json.load(open(f)):
            bad.append(os.path.basename(f) + " is empty")
    except ValueError:
        bad.append(os.path.basename(f) + " is not valid JSON")
    if os.path.getsize(f) > 5_000_000:
        bad.append(os.path.basename(f) + " is over 5 MB")
if bad:
    sys.exit("\n".join(bad))

jobs, was = load("jobs.json"), before("jobs.json")
near("Job titles", len(jobs), len(was), .97, 1.05)
near("Industry links", sum(len(j[5]) for j in jobs), sum(len(j[5]) for j in was), .85, 1.15)
near("Job and tool pairs", sum(len(j[7]) for j in jobs), sum(len(j[7]) for j in was), .8, 1.3)
near("Openings a year", sum(j[3] / j[6] for j in jobs) // 1, sum(j[3] / j[6] for j in was) // 1, .8, 1.25)
pl, pw = {p[0]: p for p in load("places.json")}, {p[0]: p for p in before("places.json")}
near("Places", len(pl), len(pw), .999, 1.001)
near("US workers", pl["US"][1][0], pw["US"][1][0], .93, 1.07)
near("US payroll jobs", pl["US"][2][0], pw["US"][2][0], .93, 1.07)
near("Wake County workers", pl["37183"][1][0], pw["37183"][1][0], .85, 1.15)

files = [f for f in glob.glob(OUT + "p*.json") if os.path.basename(f) not in ("places.json", "pidx.json")]
new = {r[0]: r for r in rows(files)}
old = {}
for name in subprocess.run(["git", "ls-tree", "--name-only", "HEAD", "us-job-map/d/"], cwd=os.path.join(OUT, "..", ".."), capture_output=True, text=True).stdout.split():
    n = os.path.basename(name)
    if n.startswith("p") and n not in ("places.json", "pidx.json"):
        old.update({r[0]: r for r in before(n)})
near("Jobs with filings", len(new), len(old), .9, 1.1)
for label, i, lo, hi in (("PERM approvals", 0, .6, 1.6), ("H-1B type filings", 4, .6, 1.6)):
    s = lambda d: sum(r[1][i] for k, r in d.items() if len(k) == 7 and r[1])
    near(label, s(new), s(old), lo, hi)
near("Software developer median PERM pay", new["15-1252"][1][3], old["15-1252"][1][3], .85, 1.2)
if {k.rstrip("*") for k in load("pidx.json")} != set(new):
    bad.append("The filing index does not match the filing files")

basis = load("vintage.json")[0]["wageBasis"]
area = [a[0] for a in load("areas.json")]
levels = {r[0]: r[2] for r in rows(glob.glob(OUT + "w??.json"))}
near("Wage areas", len(area), len(before("areas.json")), .95, 1.05)
wrong = sum(1 for row in levels.values() for v in row if v and not v[0] <= v[1] <= v[2] <= v[3])
if wrong:
    bad.append(f"{wrong} wage rows have levels out of order")
here = dict(load("ctyarea.json"))["37183"]
wo = {r[0]: r[2] for r in before("w15.json")}["15-1252"][dict(before("ctyarea.json"))["37183"]]
near("Software developer Level I, Wake County", levels["15-1252"][here][0], wo[0], .95, 1.6)
near("Counties with a wage area", len(load("ctyarea.json")), len(before("ctyarea.json")), .999, 1.001)

table = "| Check | Now on the site | This update | Change |\n| --- | ---: | ---: | ---: |\n" + "\n".join(notes)
print(table + f"\n\nWage levels: {'after' if basis == 'new' else 'before'} the February 9, 2027 rule.")
if bad:
    sys.exit("\nStopped:\n" + "\n".join("- " + b for b in bad))
