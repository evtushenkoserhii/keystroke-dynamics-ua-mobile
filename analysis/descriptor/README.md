# Scripts of the KDUA-Mobile data article (Data in Brief)

These scripts reproduce every number in the Technical validation section of the data article
and both figures. They read only the published dataset (version 1.0, https://doi.org/10.5281/zenodo.23691798)
and nothing else.

| Script | Produces | Used in the article |
| --- | --- | --- |
| `scripts/01_technical_validation.py` | `results/01_sampling_rates.csv`, `results/01_compliance.csv`, `results/01_conditions.csv`, `results/01_incidence.csv`, `results/01_technical_validation.txt` | Table 3 (achieved sensor rates), Table 4 (typing condition as assigned and as measured), counts in Data description and Limitations |
| `scripts/02_figures.py` | `figures/fig1_person_device.png/.pdf`, `figures/fig2_condition_compliance.png/.pdf` | Fig. 1, Fig. 2 |
| `scripts/02_figures_uk.py` | the same figures with Ukrainian labels (`*_uk`) | Ukrainian version of the article |

The equal error rates (Table 5) are reproduced by `code/baseline_eer.py` of the dataset itself.

## How to run

1. Download and unpack the dataset archive from Zenodo (the GitHub repository does not hold the sensor files).
2. Install the requirements: `pip install -r requirements.txt` (tested with Python 3.10, pandas 2.3, numpy 2.2, pyarrow 25, matplotlib 3.10).
3. From this folder run:

```
KDUA_DATASET=/path/to/unpacked/dataset python scripts/01_technical_validation.py
python scripts/02_figures.py
```

On Windows (PowerShell): `$env:KDUA_DATASET="C:\path\to\dataset"; python scripts\01_technical_validation.py`.

`results/` and `figures/` are created next to `scripts/`. Figure 2 places points with a fixed random seed, so the output is identical on every run.
