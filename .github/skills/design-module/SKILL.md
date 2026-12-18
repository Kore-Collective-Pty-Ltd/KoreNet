---
name: design-module
description: Design a new Kore module or activation candidate with contracts, dependencies, governance, and rollout path.
disable-model-invocation: true
argument-hint: module-name-and-domain
---
# Design a Kore module / activation candidate

Design the module named in the user's argument (module name and domain).

Treat the request as either:
- a new implementation module, or
- an activation candidate aligned to the sovereign module catalogue.

## Output required
1. Module purpose
2. Domain and owning plane
3. Primary actors / operators
4. Inputs / outputs
5. APIs / events / contracts
6. Security and approval gates
7. Observability requirements
8. Failure modes and recovery
9. Minimal delivery slice
10. Expansion roadmap

## Mandatory cautions
- State clearly whether this appears to be an existing implemented component, a proposed implementation, or a catalogue candidate.
- Never describe a catalogue item as implemented unless evidenced in code or repository artifacts.
- If domain ambiguity exists, explicitly flag it.
