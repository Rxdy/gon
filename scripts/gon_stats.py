#!/usr/bin/env python3
"""gon-stats : tokens et coût estimé par modèle et par agent, lus dans les journaux de Claude Code.

Usage :
  python3 scripts/gon_stats.py                 # dernière session du dossier courant
  python3 scripts/gon_stats.py --all           # toutes les sessions du dossier courant
  python3 scripts/gon_stats.py --since 2026-12-01 --by-session
  python3 scripts/gon_stats.py --project ~/.claude/projects/<dossier> --json
"""
import argparse, collections, datetime, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
COLS = ("input", "cache_write", "cache_read", "output")


def load_prices():
    with open(os.path.join(HERE, "prices.json")) as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def project_dir(arg):
    if arg:
        return os.path.expanduser(arg)
    return os.path.expanduser("~/.claude/projects/" + os.getcwd().replace("/", "-"))


def read_usage(path):
    """Un message de l'API peut apparaître sur plusieurs lignes : on garde une fois par requestId."""
    seen, ts = {}, None
    for line in open(path, errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        m = d.get("message") or {}
        u = m.get("usage")
        if not u or not m.get("model") or m["model"].startswith("<"):
            continue
        key = d.get("requestId") or d.get("uuid")
        seen[key] = (m["model"], u)
        ts = ts or d.get("timestamp")
    return list(seen.values()), ts


def tally(u):
    cc = u.get("cache_creation") or {}
    w5 = cc.get("ephemeral_5m_input_tokens", 0)
    w1 = cc.get("ephemeral_1h_input_tokens", 0)
    total_w = u.get("cache_creation_input_tokens", 0)
    w5 += max(0, total_w - w5 - w1)  # écriture non ventilée : comptée en 5 min
    return {"input": u.get("input_tokens", 0), "w5": w5, "w1": w1,
            "cache_read": u.get("cache_read_input_tokens", 0), "output": u.get("output_tokens", 0)}


def cost(t, p):
    return (t["input"] * p["input"] + t["w5"] * p["cache_write_5m"] + t["w1"] * p["cache_write_1h"]
            + t["cache_read"] * p["cache_read"] + t["output"] * p["output"]) / 1e6


def new_row():
    return {"tours": 0, "input": 0, "w5": 0, "w1": 0, "cache_read": 0, "output": 0, "cout": 0.0}


def add(row, t, c):
    row["tours"] += 1
    for k in ("input", "w5", "w1", "cache_read", "output"):
        row[k] += t[k]
    row["cout"] += c


def collect(session_jsonl, prices, unknown):
    rows = collections.defaultdict(new_row)  # (source, modèle) -> ligne
    sources = [("session principale", session_jsonl)]
    sub = os.path.join(session_jsonl[:-6], "subagents")
    for f in sorted(glob.glob(os.path.join(sub, "agent-*.jsonl"))):
        meta = {}
        try:
            meta = json.load(open(f[:-6] + ".meta.json"))
        except (OSError, ValueError):
            pass
        sources.append((meta.get("agentType", "agent"), f))
    first_ts = None
    for name, f in sources:
        msgs, ts = read_usage(f)
        first_ts = first_ts or ts
        for model, u in msgs:
            t = tally(u)
            p = prices.get(model)
            if p is None:
                unknown.add(model)
            add(rows[(name, model)], t, cost(t, p) if p else 0.0)
    return rows, first_ts


def detail(session_jsonl, prices):
    """Un sous-agent par ligne : permet de comparer deux essais de la même tâche."""
    print(f"\nDétail par sous-agent — {os.path.basename(session_jsonl)[:8]}")
    head = f"{'description':<34}{'agent':<18}{'modèle':<19}{'sortie':>8}{'coût $':>9}"
    print(head); print("-" * len(head))
    for f in sorted(glob.glob(os.path.join(session_jsonl[:-6], "subagents", "agent-*.jsonl"))):
        try:
            meta = json.load(open(f[:-6] + ".meta.json"))
        except (OSError, ValueError):
            meta = {}
        per = collections.defaultdict(lambda: [0, 0.0])
        for model, u in read_usage(f)[0]:
            t, p = tally(u), prices.get(model)
            per[model][0] += t["output"]; per[model][1] += cost(t, p) if p else 0
        for model, (out, c) in per.items():
            print(f"{(meta.get('description') or '?')[:33]:<34}{meta.get('agentType','?')[:17]:<18}{model:<19}{fmt(out):>8}{c:>9.3f}")


def fmt(n):
    return f"{n:,}".replace(",", " ")


def table(rows, title):
    print(f"\n{title}")
    head = f"{'source':<20}{'modèle':<19}{'tours':>6}{'entrée':>10}{'écr.cache':>11}{'lec.cache':>12}{'sortie':>9}{'coût $':>9}"
    print(head); print("-" * len(head))
    tot = new_row()
    for (src, model), r in sorted(rows.items(), key=lambda kv: -kv[1]["cout"]):
        print(f"{src[:19]:<20}{model:<19}{r['tours']:>6}{fmt(r['input']):>10}{fmt(r['w5']+r['w1']):>11}"
              f"{fmt(r['cache_read']):>12}{fmt(r['output']):>9}{r['cout']:>9.3f}")
        for k in tot:
            tot[k] += r[k]
    print("-" * len(head))
    print(f"{'TOTAL':<39}{tot['tours']:>6}{fmt(tot['input']):>10}{fmt(tot['w5']+tot['w1']):>11}"
          f"{fmt(tot['cache_read']):>12}{fmt(tot['output']):>9}{tot['cout']:>9.3f}")
    by_model = collections.defaultdict(float)
    for (_, model), r in rows.items():
        by_model[model] += r["cout"]
    if tot["cout"] > 0:
        print("Part du coût par modèle : " + ", ".join(
            f"{m.replace('claude-', '')} {100*c/tot['cout']:.0f} %" for m, c in sorted(by_model.items(), key=lambda x: -x[1])))
        main = sum(r["cout"] for (s, _), r in rows.items() if s == "session principale")
        print(f"Session principale : {100*main/tot['cout']:.0f} % du coût ; sous-agents : {100*(tot['cout']-main)/tot['cout']:.0f} %")
    return tot


def export_sessions(out, prices):
    """Archive une ligne par session, tous projets : survit à la purge des journaux."""
    res = []
    for pd in sorted(glob.glob(os.path.expanduser("~/.claude/projects/*/"))):
        for f in sorted(glob.glob(os.path.join(pd, "*.jsonl"))):
            rows, _ = collect(f, prices, set())
            tot = sum(r["cout"] for r in rows.values())
            main = sum(r["cout"] for (src, _), r in rows.items() if src == "session principale")
            by_model = collections.defaultdict(float)
            tours = 0
            for (src, m), r in rows.items():
                by_model[m] += r["cout"]; tours += r["tours"]
            res.append({"session": os.path.basename(f)[:-6], "projet": os.path.basename(pd.rstrip("/")),
                        "date": datetime.date.fromtimestamp(os.path.getmtime(f)).isoformat(),
                        "cout": round(tot, 4), "cout_session_principale": round(main, 4),
                        "tours": tours, "cout_par_modele": {k: round(v, 4) for k, v in by_model.items()},
                        "tokens_sortie": sum(r["output"] for r in rows.values()),
                        "tokens_lecture_cache": sum(r["cache_read"] for r in rows.values())})
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False)
    print(f"{len(res)} sessions archivées dans {out} — total estimé {sum(r['cout'] for r in res):.2f} $")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project"); ap.add_argument("--all", action="store_true")
    ap.add_argument("--since", help="AAAA-MM-JJ"); ap.add_argument("--by-session", action="store_true")
    ap.add_argument("--json", action="store_true"); ap.add_argument("--export", metavar="FICHIER", help="archive une ligne par session, tous projets");  ap.add_argument("--detail", action="store_true", help="une ligne par sous-agent")
    a = ap.parse_args()
    prices, pdir = load_prices(), project_dir(a.project)
    if a.export:
        return export_sessions(os.path.expanduser(a.export), prices)
    files = sorted(glob.glob(os.path.join(pdir, "*.jsonl")), key=os.path.getmtime)
    if a.since:
        lim = datetime.datetime.fromisoformat(a.since).timestamp()
        files = [f for f in files if os.path.getmtime(f) >= lim]
    elif not a.all:
        files = files[-1:]
    if not files:
        sys.exit(f"Aucune session trouvée dans {pdir}")
    unknown, grand, per = set(), collections.defaultdict(new_row), {}
    for f in files:
        rows, ts = collect(f, prices, unknown)
        per[os.path.basename(f)[:8]] = rows
        for k, r in rows.items():
            g = grand[k]
            for c in ("tours", "input", "w5", "w1", "cache_read", "output", "cout"):
                g[c] += r[c]
    if a.json:
        print(json.dumps({"{}|{}".format(*k): v for k, v in grand.items()}, indent=1, ensure_ascii=False)); return
    if a.detail:
        for f in files:
            detail(f, prices)
    if a.by_session:
        for sid, rows in per.items():
            table(rows, f"Session {sid}")
    table(grand, f"{len(files)} session(s) — {pdir}")
    if unknown:
        print(f"\nModèles sans tarif (coût compté à 0) : {', '.join(sorted(unknown))} — à ajouter dans scripts/prices.json")
    print("\nCoût = estimation d'après scripts/prices.json, pas votre facture.")

main()
