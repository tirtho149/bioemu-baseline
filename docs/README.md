# BioEmu-1 baseline — project page

Static site for "Benchmarking BioEmu-1: Establishing a Baseline for Protein
Structural Ensemble Prediction" (AIChE Annual Meeting 2025, Boston, poster 389bm).

## The interactive part

`static/js/ensemble.js` reads two files written by the harness in
`code/bioemu-baseline`:

```
data/<case>_ensemble.pdb    multi-model PDB, the structures 3Dmol.js draws
data/<case>_ensemble.json   per-frame PCA coordinates, Rg, RMSD, free-energy surface
```

To regenerate them for a different protein:

```bash
cd ~/Desktop/Research/code/bioemu-baseline
.venv-eval/bin/python src/export_web.py --samples samples --name <case> --out web/data
cp web/data/<case>_ensemble.* ~/Desktop/Research/websites/bioemu-baseline.github.io/data/
```

Then set `data-case="<case>"` on `#ens` in `index.html`.

The viewer, the scatter, the free-energy surface and the Rg histogram are linked:
clicking a point loads the nearest exported structure, and the current structure
is marked in every panel. Everything is vanilla JS and inline SVG; 3Dmol.js is
vendored in `static/js/`, so the page has no runtime CDN dependency.

## Results table

The numbers in `#results` stay marked *pending run* until the sampling array and
the scoring job finish; they are then copied from
`code/bioemu-baseline/results/baseline_table.csv`. Nothing is written into the
table that a run has not produced.

## Publishing

GitHub Pages, like the other project sites: push to the repo, or use the Chrome
upload page (the tokens here cannot push to new repos).
