"""Find the newest government files and compare them with the ones the site was built from.

python sources.py check    print what changed; sets changed=true or false for GitHub Actions
python sources.py download save every file to $WORK
python sources.py save     record the files just used in sources.json
"""
import datetime, json, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("WORK", os.path.join(HERE, "work"))
SAVED = os.path.join(HERE, "sources.json")
DOL = "https://www.dol.gov"
ONET = "https://www.onetcenter.org/dl_files/database/db_{}_{}_text.zip"
ACS = "https://www2.census.gov/programs-surveys/acs"
QCEW = "https://data.bls.gov/cew/data/api/{}/a/industry/{}.csv"
QCEW_CODES = "10 11 21 22 23 31_33 42 44_45 48_49 51 52 53 54 55 56 61 62 71 72 81 92".split()
INDUSTRIES = "11 21 22 23 31 42 44 48 51 52 53 54 55 56 61 62 71 72 81 93".split()
AGENT = {"User-Agent": "soletechie-job-map/1.0 (+https://www.soletechie.com/us-job-map/)"}


def request(url, method="GET", tries=4):
    for n in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT, method=method), timeout=120)
        except urllib.error.HTTPError as e:
            if e.code == 404 or (method == "HEAD" and e.code in (401, 403)):
                return None  # not published yet; must() stops the run if nothing older turns up either
            if n == tries - 1:
                raise RuntimeError(f"{url} answered {e.code}") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if n == tries - 1:
                raise RuntimeError(f"{url} could not be reached: {e}") from e
        time.sleep(10 * (n + 1))


def mark(url):
    r = request(url, "HEAD")
    if r is None:
        return None
    return {"url": url, "size": r.headers.get("Content-Length"), "day": (r.headers.get("Last-Modified") or "")[5:16]}  # servers disagree by minutes


def must(found, what):
    if not found:
        raise RuntimeError(f"Could not find {what}. The agency may have moved or renamed it.")
    return found


def find():
    out, year = {}, datetime.date.today().year
    # O*NET: walk forward from the version in use
    major, minor = 31, 1
    if os.path.exists(SAVED):
        m = re.search(r"db_(\d+)_(\d+)_", json.load(open(SAVED))["onet"]["url"])
        major, minor = int(m[1]), int(m[2])
    best = None
    for a, b in [(major, x) for x in range(minor, minor + 5)] + [(major + 1, x) for x in range(5)]:
        best = mark(ONET.format(a, b)) or best
    out["onet"] = must(best, "the O*NET database")

    # Labor Department filings: every file of the two newest fiscal years
    page = request(DOL + "/agencies/eta/foreign-labor/performance").read().decode("utf-8", "replace")
    for key, name in (("perm", "PERM"), ("lca", "LCA"), ("pw", "PW")):
        links = {}
        for href, fy, q in re.findall(rf'href="([^"]*/{name}_Disclosure_Data_FY(20\d\d)_Q(\d)\.xlsx)"', page):
            links[int(fy), int(q)] = href if href.startswith("http") else DOL + href
        must(links, f"{name} filings")
        for fy in sorted({k[0] for k in links})[-2:]:
            quarters = sorted(q for f, q in links if f == fy)
            # PERM and wage request files are cumulative; H-1B files hold one quarter each
            for q in quarters if key == "lca" else quarters[-1:]:
                out[f"{key}_{fy}_q{q}"] = must(mark(links[fy, q]), links[fy, q])

    page = request("https://flag.dol.gov/wage-data/wage-data-downloads").read().decode("utf-8", "replace")
    zips = re.findall(r'href="([^"]*OFLC_Wages_(\d{4})-\d\d[^"]*\.zip)"', page)
    newest = max(must(zips, "the OFLC wage file"), key=lambda z: z[1])[0]  # the first listed wins a tie
    out["wages"] = must(mark(newest if newest.startswith("http") else "https://flag.dol.gov" + newest), newest)

    for y in range(year - 1, year - 5, -1):
        a = mark(f"{ACS}/summary_file/{y}/table-based-SF/data/5YRData/acsdt5y{y}-c24010.dat")
        p = a and mark(f"{ACS}/data/pums/{y}/5-Year/csv_pus.zip")
        if a and p:
            out["acs"], out["pums"] = a, p
            break
    must(out.get("acs"), "the Census survey files")
    for y in range(year, year - 4, -1):
        q = mark(QCEW.format(y, "10"))
        if q:
            out["qcew"] = q
            break
    must(out.get("qcew"), "the BLS county job files")
    return out


def fetch(url, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for n in range(4):
        r = must(request(url), url)
        want = int(r.headers.get("Content-Length") or 0)
        try:
            with open(path + ".part", "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
        except (TimeoutError, ConnectionError, OSError) as e:
            print("retrying", url, e)
        if os.path.exists(path + ".part") and (not want or os.path.getsize(path + ".part") == want):
            os.replace(path + ".part", path)
            print("saved", os.path.basename(path), os.path.getsize(path) // 1_000_000, "MB", flush=True)
            return
        time.sleep(15 * (n + 1))
    raise RuntimeError(f"{url} did not download completely")


def path(key, url):
    return os.path.join(WORK, key + "." + url.rsplit(".", 1)[1])


def download(found):
    for k, v in found.items():
        if k != "qcew":
            fetch(v["url"], path(k, v["url"]))
    y = re.search(r"/api/(\d+)/", found["qcew"]["url"])[1]
    for c in QCEW_CODES:
        fetch(QCEW.format(y, c), os.path.join(WORK, "qcew", c + ".csv"))
    for i in INDUSTRIES:
        fetch(f"https://www.onetonline.org/find/industry?i={i}", os.path.join(WORK, "industry", i + ".html"))
        time.sleep(1)
    json.dump(found, open(os.path.join(WORK, "found.json"), "w"), indent=1)


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "check"
    if step == "save":
        found = json.load(open(os.path.join(WORK, "found.json")))
        json.dump(found, open(SAVED, "w"), indent=1)
    else:
        found = find()
        old = json.load(open(SAVED)) if os.path.exists(SAVED) else {}
        diff = [k for k in sorted(set(found) | set(old)) if found.get(k) != old.get(k)]
        print("Changed: " + ", ".join(diff) if diff else "Nothing new")
        if step == "download":
            download(found)
        elif os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"changed={'true' if diff else 'false'}\nwhat={', '.join(diff)}\n")
