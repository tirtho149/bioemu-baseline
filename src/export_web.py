"""Export one sampled ensemble as a small, self-contained bundle for the website.

Produces, for a chosen protein:
  ensemble.pdb   a multi-model PDB of representative frames (3Dmol.js reads this)
  ensemble.json  per-frame coordinates in a 2D PCA space, radius of gyration,
                 RMSD to the medoid, and a free-energy surface on that space

The 2D space is PCA over pairwise C-alpha distances, which is rotation invariant
and needs no reference structure, so the same code works for any sequence.

    python src/export_web.py --samples samples/ --name chignolin \
        --out web/data --max-models 40
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

KT_KCAL = 0.593  # kcal/mol at 298 K


def pairwise_ca_distances(traj) -> np.ndarray:
    ca = traj.topology.select("name CA")
    xyz = traj.xyz[:, ca, :]  # (frames, residues, 3)
    diff = xyz[:, :, None, :] - xyz[:, None, :, :]
    d = np.sqrt((diff**2).sum(-1))
    iu = np.triu_indices(d.shape[1], k=1)
    return d[:, iu[0], iu[1]]


def free_energy_surface(x: np.ndarray, y: np.ndarray, bins: int = 36) -> dict:
    h, xe, ye = np.histogram2d(x, y, bins=bins)
    p = h / h.sum()
    with np.errstate(divide="ignore"):
        f = -KT_KCAL * np.log(p)
    f -= np.nanmin(f[np.isfinite(f)])
    f = np.where(np.isfinite(f), f, None)
    return {
        "x_edges": [round(v, 3) for v in xe.tolist()],
        "y_edges": [round(v, 3) for v in ye.tolist()],
        # row-major, rows = x bins, columns = y bins; null where no sample landed
        "free_energy": [[None if v is None else round(float(v), 3) for v in row] for row in f.tolist()],
        "units": "kcal/mol",
        "temperature_K": 298,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--samples", type=Path, default=Path("samples"))
    p.add_argument("--name", required=True, help="Sub-directory under --samples.")
    p.add_argument("--out", type=Path, default=Path("web/data"))
    p.add_argument("--max-models", type=int, default=40, help="Frames written to the PDB.")
    p.add_argument("--label", default=None, help="Human-readable name for the site.")
    args = p.parse_args()

    import mdtraj as md

    d = args.samples / args.name
    xtc, top = d / "samples.xtc", d / "topology.pdb"
    if not (xtc.is_file() and top.is_file()):
        raise SystemExit(f"missing {xtc} or {top}")

    traj = md.load(str(xtc), top=str(top))
    traj.superpose(traj, 0)
    n = traj.n_frames
    print(f"{args.name}: {n} frames, {traj.n_residues} residues")

    feats = pairwise_ca_distances(traj)
    feats = feats - feats.mean(0, keepdims=True)
    # PCA by SVD: no sklearn dependency, and n is small.
    u, s, _ = np.linalg.svd(feats, full_matrices=False)
    pc = u[:, :2] * s[:2]
    var = (s**2) / (s**2).sum()

    rg = md.compute_rg(traj)
    # Medoid in PC space is the single structure that best represents the ensemble.
    centre = pc.mean(0)
    medoid = int(np.argmin(((pc - centre) ** 2).sum(1)))
    rmsd = md.rmsd(traj, traj, medoid) * 10.0  # nm -> angstrom

    # Spread the exported frames over the ensemble instead of taking the first k.
    step = max(1, n // args.max_models)
    keep = list(range(0, n, step))[: args.max_models]
    if medoid not in keep:
        keep[0] = medoid
    keep = sorted(set(keep))

    args.out.mkdir(parents=True, exist_ok=True)
    traj[keep].save_pdb(str(args.out / f"{args.name}_ensemble.pdb"))

    bundle = {
        "name": args.name,
        "label": args.label or args.name,
        "n_frames": int(n),
        "n_residues": int(traj.n_residues),
        "sequence": "".join(r.code or "X" for r in traj.topology.residues),
        "pc_variance": [round(float(v), 4) for v in var[:2]],
        "medoid_frame": medoid,
        "exported_frames": keep,
        "frames": [
            {
                "i": int(i),
                "pc1": round(float(pc[i, 0]), 4),
                "pc2": round(float(pc[i, 1]), 4),
                "rg": round(float(rg[i] * 10.0), 3),       # angstrom
                "rmsd": round(float(rmsd[i]), 3),          # angstrom, to medoid
                "exported": i in keep,
            }
            for i in range(n)
        ],
        "fes": free_energy_surface(pc[:, 0], pc[:, 1]),
    }
    out_json = args.out / f"{args.name}_ensemble.json"
    out_json.write_text(json.dumps(bundle))
    print(f"wrote {out_json} ({out_json.stat().st_size / 1024:.0f} KB) and the PDB "
          f"with {len(keep)} models")
    return 0


if __name__ == "__main__":
    sys.exit(main())
