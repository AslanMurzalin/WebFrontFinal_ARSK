# QazCord load-test method

This method describes the model used by `load-tests/qazcord.js`. It is a plan
for reproducible runs, not a claim that the seven tiers have been executed.

## Little's Law

For a steady flow, `L = λW`: concurrent active users (`L`) equal arrival rate
(`λ`, requests per second) multiplied by the average user cycle time (`W`,
seconds). For a target active-user tier `U`, a configured think time `T`, and
an estimated request count `R` per cycle:

`target RPS ≈ U × R / (T + request service time)`

The script keeps protocol and browser users separate. `TIER=1K`, `5K`, `10K`,
`25K`, `50K`, `75K`, or `100K` sets the protocol VU target to the corresponding
number. Numeric forms such as `TIER=1000` remain accepted. `RAMP_UP`, `HOLD`,
`THINK_TIME_SECONDS`, `BROWSER_VUS`, `BASE_URL`, `BROWSER_BASE_URL`, and
`AUTH_TOKEN` are explicit run parameters.

## Personas and flows

The intended mix is 60% browser/readers, 25% active creators/mutators, 10%
search/filter users, and 5% WebSocket or webhook-heavy users. The current
script exposes the flow tags `guild-list`, `channel-list`, `message-write`, and
`websocket`; a run must record the chosen persona allocation and any deviation
from these weights in its result metadata.

Every protocol user performs authenticated or unauthenticated guild/channel
reads, an authenticated message write when a channel is available, and a
WebSocket connection. Browser users open the application and perform a real
page interaction. No scenario calls `GET /health`.

## Safe execution

Use a sandbox/mock deployment for metered integrations. Start with a low tier,
record k6 JSON output and OTel/DB metrics, then increase one tier at a time.
The machine, database pool, pod replicas, and browser capacity must be recorded
with each run. If a tier cannot be run, record `not run` and the concrete reason
instead of extrapolating numbers.
