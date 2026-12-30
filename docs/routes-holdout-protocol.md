# Held-out check on the routes: rules fixed in advance

Written and committed before any data on real job-to-job moves was fetched. The rules
and the route list (`output/routes.csv`, `output/routes_pool.csv`) are fixed at that
commit. A later route list is a new version and must be reported as one, with the number
of times the check has been run.

## Who sees what

A separate checking agent fetches the data and keeps it outside the repository. The agents
that build routes receive only PASS, FAIL or NOT TESTABLE for each test below, plus the
source name and its coverage. They do not receive scores, counts or per-route results.

## What counts as held-out data

Observed moves of real people between occupations (survey panels or resumes), for the US,
Virginia or Richmond. Skill-similarity scores, O\*NET relatedness, and anything modelled
from them do not count. It must cover at least 17 of the 33 source occupations. The study's
own OEWS counts do not count. If nothing reachable qualifies, every test is NOT TESTABLE.

## Measure

lift(s, d) = share of people leaving s who enter d, divided by the share of all
occupation changers who enter d. Where the data uses Census occupation codes, routes are
mapped to them, and routes that collapse into the same code pair are counted once.
A pair in a covered source with no observed moves has lift 0.

## Tests

| Test | Pass rule |
|:---|:---|
| T1 routes are used | at least 60% of grade A and B routes have lift above 1 |
| T2 routes beat alternatives | within-source AUC of lift, A and B routes against the rest of the pool, at least 0.70, and permutation p below 0.01 (labels shuffled within source, 10,000 draws) |
| T3 clerical | T2's AUC rule for customer service, bookkeeping and receptionists together, permutation p below 0.05 |
| T4 present routes | T1 and T2 applied to grade A routes alone, which are the study's existing 28 |
| T5 two-step routes | at least 60% of the legs of grade C routes have lift above 1 |

A pass shows that people do make these moves. It does not show that they were displaced,
that they were in Richmond, or that they earned more.
