# CNS-DB

Collating a dataset of CNS available molecules and predictive modelling of blood brain barrier permeability using conformal predictors including the evaluation on drugs and drug candidates from ChEMBL database. 


## Setup

Requires Python 3.10 and a current version of [uv](https://docs.astral.sh/uv/guides/projects/). 
Dependencies are defined in `pyproject.toml` and pinned in `uv.lock`.

From the repository root:

```sh
git submodule update --init --recursive
uv sync --locked
cd cns_db
uv run --locked jupyter lab
```

## Notebooks

Main notebooks are available within `cns_db/`. The numbered workflow is:

| Notebooks | Purpose                                                                |
| --- |------------------------------------------------------------------------|
| `01`–`03` | Dataset generation, comparison with B3DB, and train/test splitting     |
| `04`–`05` | Split analysis and predictive-performance comparison                   |
| `06` | Regression modelling of available logBB                                |
| `07`, `07a`, `07b` | Classification, conformal prediction, and simplified-index exploration |
| `08` | Application to ChEMBL drugs and candidates                             |

## Data and outputs

Source data is available in `data/`, Some ChEMBL and DrugBank inputs are not included in the repository due to licensing.

Generated datasets and predictions can be found in `cns_db/`, figures in `cns_db/figures/`, and saved models in `cns_db/models/`. Keep the [notebook caches](cns_db/caches/README.md) to reproduce cached lookups. The conformal model fitted on all CNS-DB records is the application model; the training-only model is used for held-out test evaluation.

## License

This code is released under the [MIT License](LICENSE). Third-party data and dependencies retain their respective licenses.
