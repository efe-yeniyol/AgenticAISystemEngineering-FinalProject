# TaskNest architecture (v0.3)

- `app/pricing.py` – plan prices and discounts, used by the billing service.
- `app/tasks.py` – in-memory TaskStore; the API layer wraps it.
- `app/users.py` – SQLite user lookup. All SQL must use parameterised queries.
- Deploys: `staging` is automatic on merge to `main`; `production` needs a human release manager.
- Customer data (`data/`) is confidential and may only be processed inside the company.
