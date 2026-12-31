import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("WORK", os.path.join(HERE, "work"))
OUT = os.path.join(os.environ.get("OUT", os.path.join(HERE, "..", "us-job-map", "d")), "")


def dump(name, rows):
    """Write one JSON array with a record per line."""
    with open(OUT + name, "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]")


def load(name):
    return json.load(open(OUT + name))


def vintage(**new):
    """Record which release each source came from. The page shows these."""
    p = OUT + "vintage.json"
    v = json.load(open(p))[0] if os.path.exists(p) else {}
    v.update(new)
    dump("vintage.json", [v])
