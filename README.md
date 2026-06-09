# EXP-003 Commons

Analysis reproducibility repository for:

**Stability Constraints in Shared Resource Environments: Phase Transitions, Free-Riding, and Institutional Rescue in a Multi-Agent Commons**

This repository validates the numeric claims in EXP-003 from frozen experiment artifacts. It does not rerun the original simulation. The original simulations were run with the TypeScript `kairos-core` engine inside `kairos-spindle`; this public artifact starts from produced data summaries and reproduces the paper-level analysis checks.

## Reproduce

Requirements:

- Python 3.11 or newer

Run:

```bash
python3 scripts/validate_data.py
```

Or run the full local reproduction entry point:

```bash
bash scripts/reproduce.sh
```

The validation script checks:

- Phase 1 deterministic commons baselines and Kmax search
- Phase 2 deterministic mixed-population sweep
- Phase 3 stochastic phase-transition, selected survival-rate, and significance claims
- Phase 4 institutional mechanism claims for tax, rotation, and subsidy

## Data Boundary

The checked-in files under `data/artifacts/` are compact processed artifacts sufficient to reproduce the paper-level analysis. Raw simulation outputs are intentionally not included in this Git repository because the full EXP-003 artifact directory is large.

Included processed artifacts:

- `phase2-sweep.json`
- `phase3-stats.json`
- `phase3-stats.csv`
- `phase4-institutions.json`
- `phase4-institutions.csv`

Planned archival target for full raw artifacts:

- Zenodo DOI: TBD
- Object storage fallback: TBD

When a public archive is available, update `data/README.md` and `data/manifest.json` with the DOI or bucket URL, file hashes, and restore instructions.

## Artifact Note

The Phase 3 validator uses the aggregate mean survival rates recorded in `phase3-stats.json`. An earlier paper table labels a column as "mean survival rate (surviving cells)" with rounded values around 0.84-0.85; direct computation from `phase3-stats.csv` gives higher surviving-cell means. The artifact-backed aggregate rates and selected appendix survival rates are validated here.

## Provenance

- Experiment: EXP-003 Commons
- Original workspace: `kairos-spindle`
- Original engine path: TypeScript `kairos-core`
- Public scope: analysis reproducibility from frozen artifacts
- Full simulation rerun: out of scope for this repository

## Repository Layout

```text
analysis/                 Python analysis and validation package
data/artifacts/            Processed JSON/CSV artifacts used by validation
scripts/                   CLI entry points
tests/                     Smoke tests for the validation path
results/expected/          Generated validation summary output
```

## License

This repository uses a mixed-license structure:

- Code and scripts are licensed under the MIT License. See `LICENSES/MIT.txt`.
- Processed data artifacts, result summaries, figures, documentation, and paper-adjacent materials are licensed under Creative Commons Attribution 4.0 International (CC BY 4.0), unless otherwise noted. See `LICENSES/CC-BY-4.0.txt`.

The raw artifact archive, when published separately, should use CC BY 4.0 unless its archive record states otherwise.
