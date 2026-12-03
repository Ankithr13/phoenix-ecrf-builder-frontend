# ecrf_testkit

Shared helpers for the extended test suites (`tests/s01_…` to `tests/s15_…`).
The original tests in `tests/test_*.py` do not use it and are not changed by it.

| Module | What it gives a test |
| --- | --- |
| `accounts` | The nine demo accounts by a short key (`admin`, `data_manager`, `site_coordinator`, …). |
| `clients` | One signed-in HTTP client per account, reused. `ok(response, "what")` asserts success and shows the body on failure. |
| `worlds` | A study at a chosen stage, built through the real API: `empty`, `draft`, `reviewed`, `locked`, `enrolled`, `seeded`, `approved`. |
| `entry` | Data-entry requests. `clean_visit(draft, visit)` is a complete visit that raises no query; override one value to test one rule. |
| `forms` | Read a draft form: fields by visit and name, ranges, repeats. |
| `dbtools` | Row counts, schema readers and lookups for assertions. |
| `oracles` | Every formula written a second time, independently of `ecrf`, in Decimal arithmetic. |
| `builders` | Synthetic `FieldDef` / `DraftECRF` objects and protocol text from a seed. No database. |
| `libs` | `need("hypothesis")` skips a test when an optional library is not installed. |
| `plugin` | The fixtures and markers; each suite's `conftest.py` imports it. |

## Writing a test

```python
import pytest
from ecrf_testkit import forms

pytestmark = pytest.mark.api

def test_weight_is_listed(seeded_world):          # one study for the whole module
    row = seeded_world.row("BGH-001", "Screening", forms.WEIGHT)
    assert row["status"] == "submitted"

def test_an_out_of_range_value_raises_a_query(fresh_enrolled):   # a new study for this test
    w = fresh_enrolled
    ...
```

Rules that keep the suites fast and independent:

1. **One world fixture per module.** A world owns the whole test database.
   Use `seeded_world` (shared, read-only) or `fresh_seeded` (rebuilt per test),
   not both in one module. For different worlds in different classes use
   `plugin.class_world("seeded")`.
2. **Shared worlds are read-only.** A test that changes data asks for a
   `fresh_*` world.
3. **Never `from conftest import …`** in a suite. Import from `ecrf_testkit`.
4. **Optional libraries are optional.** Start the module with
   `hypothesis = libs.need("hypothesis")`.

## Why the suites are packages

Every `tests/sNN_*/` folder has an `__init__.py`. Without it pytest would
import each folder's `conftest.py` under the bare name `conftest` and replace
the one the original tests import from.
