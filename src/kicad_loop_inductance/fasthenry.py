"""Run FastHenry on a model and read the port impedance back."""
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


class SolverError(Exception):
    pass


def find_binary(explicit=None):
    for c in (explicit, os.environ.get("FASTHENRY"), shutil.which("fasthenry")):
        if c and Path(c).is_file():
            return str(c)
    raise SolverError("fasthenry not found. Build it with scripts/build_fasthenry.sh, then put it on PATH, "
                      "set FASTHENRY=/path/to/fasthenry or pass --fasthenry")


def solve(text, freq, binary=None, keep=None, timeout=1800):
    """Returns (R ohm, L henry) seen at the model's port at `freq`."""
    exe = find_binary(binary)
    tmp = Path(tempfile.mkdtemp(prefix="loop-inductance-"))
    try:
        (tmp / "loop.inp").write_text(text)
        try:
            r = subprocess.run([exe, "loop.inp"], cwd=tmp, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise SolverError(f"fasthenry ran over {timeout} s; use a coarser mesh or a smaller margin") from None
        zc = tmp / "Zc.mat"
        if keep:
            keep = Path(keep)
            keep.parent.mkdir(parents=True, exist_ok=True)
            keep.write_text(text)
        if r.returncode != 0 or not zc.is_file():
            tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-6:])
            raise SolverError(f"fasthenry failed:\n{tail}")
        m = re.findall(r"([-+]?[\d.]+(?:e[-+]?\d+)?)\s*([-+][\d.]+(?:e[-+]?\d+)?)j", zc.read_text(), flags=re.I)
        if not m:
            raise SolverError("no impedance in fasthenry's Zc.mat")
        re_z, im_z = float(m[-1][0]), float(m[-1][1])
        return re_z, im_z / (2 * math.pi * freq)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
