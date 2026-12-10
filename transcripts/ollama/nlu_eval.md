# NLU evaluation – backend `ollama` (model: qwen3:4b)

Utterances: 28 · repeats: 3 · today fixed to 2026-12-09

| Metric | Value |
|---|---|
| Intent accuracy | 25/28 = 89% |
| patient_id accuracy | 1/1 = 100% |
| visit_id accuracy | 1/1 = 100% |
| department accuracy | 8/8 = 100% |
| category accuracy | 12/12 = 100% |
| visit_date accuracy | 5/5 = 100% |
| contact_method accuracy | 1/1 = 100% |
| is_correction accuracy | 2/2 = 100% |
| Hallucinated IDs | 0 |
| Latency p50 | 1473.7 ms |
| Latency p95 | 1938.2 ms |

## Errors

- intent | 'my number is 9876500004': expected provide_info, got greet
- intent | 'go ahead and submit it': expected confirm, got restart
- intent | 'email me please': expected provide_info, got help
