# Tests

```bash
pip install pytest
pytest -m "not network"   # 231 offline tests, under a second
pytest                    # everything, ~2 minutes against live services
```

| File | Covers |
|---|---|
| `test_resolution.py` | Which endpoint and layer each dataset resolves to, and catalogue integrity. Cross-checks the SDK against `scripts/build_site_data.py`, which asks every service what its layers actually are. |
| `test_errors.py` | Failure modes. Every error path must raise `GisError` with an actionable message — never a raw urllib/JSON/XML exception, and never a silent wrong answer. Mostly mocked, so it runs offline. |
| `test_api_surface.py` | The public contract: response shapes, parameter coverage, docstring and type-hint accuracy, paging. |

`conftest.py` provides a session-scoped HTTP cache so the live run stays polite
to council servers, and registers the `network` marker.

## Why these exist

Three agents wrote them by testing the SDK independently, and between them found
25 defects — including several silent wrong answers: `hilltop_data` returning a
different measurement than the one asked for, `search(queryable=True)` hiding the
datasets whose endpoints had to be researched, and `features()` truncating at
2000 rows without saying so. The tests now assert the fixed behaviour, so those
cannot come back unnoticed.
