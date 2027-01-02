# Regional simulation exercise pack

This is a synthetic scenario pack for campaign #9817 / M01, M02, M09 and M10.
It does not establish empirical model accuracy, an actual deployment profile,
institutional acceptance, banking authority or available funds.

| Pack | Exercise assumptions (illustrative, not observed) |
|---|---|
| `za-banking` | Reuses the existing South Africa banking fixtures: outflow, infrastructure and operational disruption. |
| `africa-regional-banking` | Cross-border corridor disruption, power/network outage and counterparty outflow. Africa is not modeled as a single real-world jurisdiction. |
| `nl-banking` | Flood/infrastructure stress, market outflow and cyber-processing outage. |
| `global-infrastructure-hypothesis` | Hypothetical financial infrastructure: cross-jurisdiction refusal, partition and liquidity cascade. No sovereign status, diplomatic immunity, passport acceptance, jurisdictional endorsement or authority is assumed or asserted. |

All inputs are normalized illustrative decimal values. They are not bank data,
real settlement observations, regional empirical estimates, or forecasts. The
ESSL producer uses its existing six-round deterministic cascade; the RCE
producer computes illustrative goal gaps and ALIE uses the existing native
driver (no Python approximation). K-ALEF receipts remain
`SIMULATION_REVIEW_ONLY`. Each plan requires independent review; none can
authorize execution or model promotion.

## Reproduce an exercise

From the repository root, generate the selected request on a trusted local
machine (the generator writes only to stdout):

```sh
python ESSL/integration/regional_scenario_pack.py --region nl-banking --engine ESSL > /tmp/nl-essl.json
python ESSL/integration/scenario_runtime.py /tmp/nl-essl.json --profile standalone --tenant synthetic-bank-lab --compartment nl-banking
```

Use `--engine RCE` for goal-gap evaluation and `--engine ALIE` with the
approved native driver supplied to `scenario_runtime.py --alie-driver`.
See the existing README and CI for native compilation. The synthetic global
pack uses tenant `synthetic-infrastructure-lab`; other packs use
`synthetic-bank-lab`. The scope is provided separately to the runtime and
must exactly match. The four profile values are supported for offline contract
tests only; a profile selector does not provision a tenant, authorize a
managed environment or demonstrate network/identity isolation.

```sh
python -m unittest discover -s ESSL/integration/tests -p 'test_kalef_regional_scenario_pack.py' -v
```

The existing integration workflow discovers this test. It covers deterministic
runs, distinct scenario and dataset receipts, cross-scope and live classification
refusal, native-driver requirement and all four profile contract combinations.
Native ALIE cases require the actual compiled CI driver; missing driver does not
become a passing ALIE test.
