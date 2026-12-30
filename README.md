# AI Exposure and Employment Change in the Richmond Metropolitan Area

Occupation-level evidence on where AI-exposed work sits in the Richmond, Virginia economy,
what happened to employment in that work between May 2023 and May 2025, and what the
region's occupational structure implies about whether displaced workers have anywhere to
go.

The analysis joins Anthropic's observed task-exposure scores to Bureau of Labor Statistics
occupational employment estimates for the Richmond MSA, covering 523 detailed occupations
and 88.4% of metropolitan employment. Every published figure is recomputed from public
source data by a verification suite that runs in the pipeline, so no number in the reports
is transcribed by hand.

## Reports

| Document | What it covers |
|:---|:---|
| [AI Exposure and Employment Change](reports/ai-exposure-and-employment-change.pdf) | The main analysis: exposure distribution, employment change, wage structure, and a robustness battery |
| [Technical Appendix](reports/technical-appendix.md) | Full occupation-level tables, generated directly from the data |
| [Transition Capacity](reports/transition-capacity.pdf) | Whether declining occupations have adjacent, durable, better-paid destinations in this labor market |
| [Tested Routes](reports/tested-routes.md) | Which routes out of the declining occupations hold up on growth, starting pay and training time |

## What the analysis finds

**Three clerical occupations contracted sharply; two of them unusually so.** Customer
service representatives, bookkeeping clerks and receptionists lost 7,570 jobs between
May 2023 and May 2025. Each decline is many times its own published sampling error, and
each carries the occupation below where it stood a decade earlier. Compared against
every other metropolitan area, bookkeeping clerks fell further than all but one of 290
and customer service representatives further than all but 24 of 332 — but receptionists
sits at the 14th percentile of 235, inside ordinary metropolitan variation. The first
two survive challenge as Richmond-specific; the third does not.

**Exposure does not predict decline.** Occupations scoring at or above 0.25 on the
exposure measure were no more likely to lose employment than those below it — 50.0% versus
40.6%, which is indistinguishable from chance. Fifteen exposed occupations *grew* over the
same window, adding 6,230 jobs against 10,800 lost by the thirteen that declined. The
aggregate decline in exposed work is carried almost entirely by the three occupations
named above; remove them and it substantially disappears.

**Wage structure separates more cleanly than employment change.** Exposed occupations
paying under $60,000 fell 10.3% while those paying more grew 1.1%, and the wage premium
attached to exposure holds at every threshold tested. This is the most transportable
result in the analysis.

**The current window is unusual but not unprecedented.** Running the same screen on
three-year windows back to 2013 puts the gap between exposed occupations and everything
else at −7.21 points for 2023–2025, the largest in the series. A gap of −5.08 appears in
2017–2019, before generative AI was publicly available. The count of exposed occupations
declining across consecutive intervals is entirely ordinary.

## What the analysis does not show

It does not establish that AI caused any of these declines. The design measures
co-occurrence between an exposure score and an employment change; interest rates,
post-pandemic normalization, offshoring, occupational reclassification and firm-specific
restructuring are each individually sufficient to explain a substantial part of the same
pattern, and the pre-2020 placebo windows show comparable gaps arising without AI.

Exposure measures whether an occupation's tasks appear in model interactions. It is not a
measure of job loss, automation risk, or capability, and "exposed" should not be read as
"at risk" — some share of the underlying usage is augmentation. The scores come from one
provider's usage data, so occupational rankings are specific to that measure and published
comparisons find exposure measures diverge substantially at the occupation level.

Section 8.9 of the main report states explicitly which findings can carry weight under
challenge and which cannot. Anyone presenting this work should read it first.

## Repository layout

```
reports/     the three documents, their LaTeX source, and figures
output/      derived tables produced by the pipeline — see output/CODEBOOK.md
data/        source inputs as retrieved, unmodified
scripts/     the analysis pipeline and the verification suite
docs/        methodology, data sources, and the robustness protocol
latex/       typesetting configuration
```

## Reproducing the analysis

Requires Python 3.11+ with `pandas`, `numpy`, `scipy`, `matplotlib` and `openpyxl`.
Building PDFs additionally requires `pandoc` and `tectonic`.

Two large inputs are not committed, because they are public, re-downloadable and run to
hundreds of megabytes: the full sixteen-vintage OEWS metro series that `build_panel.py`
reads, and the QCEW county files. Fetch them first —
[`docs/data-sources.md`](docs/data-sources.md) gives the exact URLs and the `User-Agent`
requirement that BLS enforces on scripted requests. The May 2023 and May 2025 all-metro
releases are committed, since `cross_metro.py` and `verify.py` both need them.

Then run the pipeline in order:

```bash
python3 scripts/build_base.py          # matched occupation base from the raw releases
python3 scripts/rebase_2025.py         # 2025 base, national comparison, gap decomposition
python3 scripts/national_benchmark.py  # office-support shortfall against the national trend
python3 scripts/findings.py            # summary figures
python3 scripts/build_panel.py         # sixteen OEWS vintages into one metropolitan panel
python3 scripts/qcew_geography.py      # QCEW industry series on a fixed county set
python3 scripts/robustness.py          # the adversarial tests behind Section 8
python3 scripts/cross_metro.py         # Richmond's rank among metros, behind Section 3.2
python3 scripts/figures.py

python3 scripts/pathways.py            # thresholds, family ranking, destination screen
python3 scripts/reachable.py           # pathways constrained by O*NET adjacency
python3 scripts/binding.py             # which screening condition blocks each occupation
python3 scripts/absorption.py          # capacity against reach
python3 scripts/cluster.py
python3 scripts/instruments.py
python3 scripts/thresholds.py
python3 scripts/figures_pathways.py

python3 scripts/routes.py              # candidate routes and the growth and starting-pay tests
python3 scripts/route_facts.py         # adds training, cost and openings evidence
python3 scripts/retitle_test.py        # open test: same work under other titles
python3 scripts/build_routes_page.py   # route finder page and tested-routes report

python3 scripts/verify.py              # must pass before anything is published
python3 scripts/build_appendix.py
python3 scripts/build_pdf.py all
```

`build_panel.py` caches each vintage, so the first run takes about twelve minutes and
later runs about thirty seconds.

## Verification

`scripts/verify.py` restates every figure published in the two reports as an assertion
against source data and exits non-zero on any disagreement. It is the mechanism that makes
the rest of the repository checkable rather than merely open: a reader who doubts a number
can find the check that produces it, or discover that no check covers it.

```bash
python3 scripts/verify.py
```

Figures not covered by a check should be treated as unverified. Several errors in earlier
drafts of this analysis were found precisely because a published number had no assertion
behind it.

## License

The source code in this repository is licensed under the MIT License.
See [LICENSE](LICENSE).

The derived dataset in the `output/` directory is licensed under the Creative Commons
Attribution 4.0 International License (CC BY 4.0). See [LICENSE-DATA](LICENSE-DATA).

When using the dataset, please cite:

> Ford Prior, "AI Exposure and Employment Change in the Richmond Metropolitan Area,"
> version 1.0.0, 2026. https://github.com/hack4rva/richmond-ai-impact-analysis

Third-party source materials in `data/` remain subject to their original licenses and
terms. This repository's licenses apply only to material for which the repository owner
holds the necessary rights. See [ATTRIBUTION.md](ATTRIBUTION.md) for the terms attaching
to each source, including the Bureau of Labor Statistics, the Anthropic Economic Index and
O\*NET.

## Challenging the analysis

The most useful contribution is a demonstration that something here is wrong. The
robustness section publishes the tests that went against the original hypothesis, and
[`docs/robustness.md`](docs/robustness.md) documents the protocol so it can be run against
other regions or other measures.

Of the three tests that would materially undermine the findings, the first has been run.
The cross-metropolitan comparison in Section 3.2 confirms bookkeeping clerks and customer
service representatives as extreme against the distribution of metro-level change, and
withdraws receptionists. Two remain, and neither requires data beyond what is already
public: employer confirmation that the work continues under different occupational
titles, and evidence that a small number of employers relocated or consolidated specific
operations.
