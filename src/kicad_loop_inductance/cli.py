"""kicad-loop-inductance: loop inductance of the switching loops on a KiCad board.

    kicad-loop-inductance hw/my-board/my-board.kicad_pcb            # reads my-board.loops.toml beside it
    kicad-loop-inductance board.kicad_pcb -c loops.toml --json out.json

Exit code 0: every loop is closed and within its limit. 1: a loop is open or over its limit.
2: the board, the loops file or FastHenry couldn't be used.
"""
import argparse
import json
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import __version__, board as kboard, fasthenry, model


def run_loop(b, lp, cfg, binary, keep):
    freq = float(lp.get("freq", cfg.get("freq", 1e7)))
    res = {"name": lp.get("name", lp.get("port", "?")), "port": lp.get("port"), "path": lp.get("path", []),
           "freq_Hz": freq, "max_nH": lp.get("max_nH")}
    try:
        m = model.build(b, lp["port"], lp["path"], freq=freq, margin=float(lp.get("margin", cfg.get("margin", 4.0))),
                        mesh=float(lp.get("mesh", cfg.get("mesh", 0.5))))
        res.update(filaments=m.filaments, nets=m.nets)
        kp = Path(keep) / ("".join(c if c.isalnum() else "_" for c in res["name"]) + ".inp") if keep else None
        r, l = fasthenry.solve(m.text, freq, binary, keep=kp)
        res.update(L_nH=round(l * 1e9, 2), R_mOhm=round(r * 1e3, 1))
        lim = res["max_nH"]
        res["status"] = "ok" if lim is None or res["L_nH"] <= float(lim) else "over"
    except KeyError as e:
        res.update(status="error", detail=f"the loop needs a {e.args[0]!r} entry")
    except model.LoopError as e:
        res.update(status="open", detail=str(e))
    return res


def table(results):
    rows = ["| Loop | L (nH) | Limit (nH) | R (mΩ) | Result |", "|---|---|---|---|---|"]
    for r in results:
        lim = "–" if r.get("max_nH") is None else f"{float(r['max_nH']):g}"
        if "L_nH" in r:
            word = {"ok": "ok" if r.get("max_nH") is not None else "measured", "over": "OVER LIMIT"}[r["status"]]
            rows.append(f"| {r['name']} | {r['L_nH']:.1f} | {lim} | {r['R_mOhm']:.0f} | {word} |")
        else:
            rows.append(f"| {r['name']} | – | {lim} | – | {r['status'].upper()}: {r['detail']} |")
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kicad-loop-inductance", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", help="the .kicad_pcb (pours filled and saved)")
    ap.add_argument("-c", "--config", help="loops file (default: <board>.loops.toml beside the board)")
    ap.add_argument("--loop", action="append", help="only loops whose name contains this text (repeatable)")
    ap.add_argument("--json", help="also write the results here")
    ap.add_argument("--keep", metavar="DIR", help="keep each loop's FastHenry input in DIR")
    ap.add_argument("--fasthenry", help="path to the fasthenry binary (or set FASTHENRY, or put it on PATH)")
    ap.add_argument("--jobs", type=int, default=2, help="loops solved at once (default 2)")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)

    bpath = Path(a.board)
    cpath = Path(a.config) if a.config else bpath.with_suffix(".loops.toml")
    try:
        if not bpath.is_file():
            raise FileNotFoundError(f"no board at {bpath}")
        if not cpath.is_file():
            raise FileNotFoundError(f"no loops file at {cpath}. See the README for its format")
        cfg = tomllib.loads(cpath.read_text(encoding="utf-8"))
        loops = cfg.get("loop", [])
        if a.loop:
            loops = [l for l in loops if any(t.lower() in l.get("name", "").lower() for t in a.loop)]
        if not loops:
            raise ValueError(f"{cpath} lists no loops" + (" matching --loop" if a.loop else ""))
        binary = fasthenry.find_binary(a.fasthenry)
        b = kboard.load(bpath)
        if not b.fills:
            print("note: the board has no filled pours saved in it; only tracks and vias are modelled", file=sys.stderr)
        with ThreadPoolExecutor(max(1, a.jobs)) as ex:
            results = list(ex.map(lambda lp: run_loop(b, lp, cfg, binary, a.keep), loops))
    except (FileNotFoundError, ValueError, tomllib.TOMLDecodeError, fasthenry.SolverError) as e:
        print(f"kicad-loop-inductance: {e}", file=sys.stderr)
        return 2
    print(table(results))
    if a.json:
        Path(a.json).write_text(json.dumps({"board": str(bpath), "loops": results}, indent=1) + "\n")
    return 0 if all(r["status"] == "ok" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
