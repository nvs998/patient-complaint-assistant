# NLU evaluation – backend `rules` (model: -)

Utterances: 28 · repeats: 3 · today fixed to 2026-12-09

| Metric | Value |
|---|---|
| Intent accuracy | 27/28 = 96% |
| patient_id accuracy | 1/1 = 100% |
| visit_id accuracy | 1/1 = 100% |
| department accuracy | 8/8 = 100% |
| category accuracy | 11/12 = 92% |
| visit_date accuracy | 5/5 = 100% |
| contact_method accuracy | 1/1 = 100% |
| is_correction accuracy | 2/2 = 100% |
| Hallucinated IDs | 0 |
| Latency p50 | 0.1 ms |
| Latency p95 | 0.2 ms |

## Errors

- intent | 'go ahead and submit it': expected confirm, got provide_info
- category | 'the staff were so dismissive and nobody bothered to explain anything': expected staff_behaviour, got None
