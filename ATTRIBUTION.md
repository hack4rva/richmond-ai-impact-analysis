# Third-party sources and attribution

This repository combines original analysis with data obtained from third parties. The
repository's own licenses — MIT for code, CC BY 4.0 for data — apply only to material for
which the repository owner holds the necessary rights. That means the analysis code, the
selection and organization of the data, and the derived tables produced by the pipeline.

Publishing a dataset does not confer the right to relicense every record inside it. The
sources below remain governed by their own terms, which travel with the files regardless
of anything stated elsewhere in this repository.

## What this repository's licenses cover

**Covered by CC BY 4.0** (`LICENSE-DATA`): the derived tables in `output/`. These are the
product of joining, filtering, reshaping and recomputing the sources below. The
arrangement and the computed columns are original work; the underlying observations are
not.

**Covered by MIT** (`LICENSE`): everything in `scripts/`, `latex/`, and the build
configuration.

**Not covered by either**: the contents of `data/`, which are redistributed under the
terms each source sets, described below.

## Bureau of Labor Statistics

Occupational Employment and Wage Statistics (OEWS) and Quarterly Census of Employment and
Wages (QCEW). Employment counts, wages, location quotients, relative standard errors, and
industry employment.

BLS material is in the public domain as a work of the U.S. federal government and may be
reproduced without permission. BLS is cited as the source of every employment, wage and
location-quotient figure published here. This analysis is not endorsed by the Bureau of
Labor Statistics and does not carry its emblem.

Retrieved from <https://www.bls.gov/oes/> and <https://www.bls.gov/cew/>.

## Anthropic Economic Index

`data/job_exposure.csv` — observed task exposure scores for 756 occupations.

Released by Anthropic under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Source: Anthropic Economic Index repository on Hugging Face
(`Anthropic/EconomicIndex`), file `labor_market_impacts/job_exposure.csv`, created
5 March 2026, retrieved July 2026, accompanying *Anthropic Economic Index Report: Uneven
Geographic and Enterprise AI Adoption*.

The file is redistributed here unmodified. Anthropic has not reviewed or endorsed this
analysis. The joins to Richmond employment, the thresholds applied to the scores, and
every conclusion drawn from them are solely those of the authors of this repository.

## O\*NET

`data/onet/Related Occupations.txt`, `data/onet/Job Zones.txt`,
`data/onet/Job Zone Reference.txt` — occupational adjacency and job-zone classifications,
used to construct the transition pathways in the capacity report.

This repository includes information from O\*NET OnLine by the U.S. Department of Labor,
Employment and Training Administration (USDOL/ETA). Used under the
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license. O\*NET® is a trademark
of USDOL/ETA.

The source files are redistributed unmodified. The derived tables in `output/` that draw
on them — the screened destinations, reachable pathways and binding-constraint tables —
are modifications for which USDOL/ETA bears no responsibility. USDOL/ETA has not
approved, endorsed or tested these modifications, and does not warrant their accuracy.

Retrieved from <https://www.onetcenter.org/database.html>.

## U.S. Census Bureau

Metropolitan statistical area delineation files, used to establish which counties
constitute the Richmond MSA in each survey vintage and to quantify the boundary change
between the May 2023 and May 2024 releases.

Census Bureau material is in the public domain as a work of the U.S. federal government.

## Greater Richmond Partnership

The largest-employers compilation is a third-party list. Individual headcount figures are
cited in the employer-context section of the exposure report; the compilation itself is
not reproduced in this repository.

## Not included

No proprietary, confidential, personal or individually identifiable data is used anywhere
in this analysis. Every figure published here derives from a public source that any
reader can retrieve independently, which is the property the reproduction pipeline exists
to demonstrate.
