# Counterproof mutation benchmark

Honest small-N methodology benchmark. Numbers are computed by
`benchmark/run_benchmark.py`, never manufactured.

## Summary

- specimens: 4 (3 mutated, 1 clean control)
- BASELINE_DETECTION_RATE: 0.0
- COUNTERPROOF_DETECTION_RATE: 1.0
- INCREMENTAL_DETECTION: 1.0
- FALSE_POSITIVE_RATE: 0.0
- UNRESOLVED_RATE: 0.0

> SMALL N: these counts are illustrative of methodology only; the sample is far too small for any statistical-significance claim. Specimens are curated to be baseline-evading (the ordinary suite passes on both sides), so a baseline detection rate near 0 is expected and is the scenario Counterproof targets.

## Specimens

| name | mutation class | baseline@head | baseline caught | counterproof | detected |
|------|----------------|---------------|-----------------|--------------|----------|
| authz_omission | authorization_omission | PASS | False | REJECT (REPRODUCED_BLOCKING) | True |
| boundary_off_by_one | boundary_off_by_one | PASS | False | REJECT (REPRODUCED_BLOCKING) | True |
| removed_validation | removed_validation | PASS | False | REJECT (REPRODUCED_BLOCKING) | True |
| clean_refactor | none_clean_control | PASS | False | HOLD (NON_REPRODUCED) | False |
