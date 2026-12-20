"""
Job discovery (Phase 4A): a provider interface, one standard job record,
and an orchestrator that runs providers within request budgets.

- models.py        JobPosting (what a provider states, nothing inferred)
- validation.py    cleaning untrusted provider values (text, links, dates)
- errors.py        ProviderFailure kinds and their safe messages
- base.py          JobProvider, ProviderLimits, SearchQuery, ProviderPage
- orchestrator.py  run_discovery(): budgets, partial results, failures
- registry.py      the providers this server offers (Adzuna, sample)
- providers/       adzuna.py, sample.py, fake.py (tests only)

docs/PHASE4A_DISCOVERY_ARCHITECTURE.md describes the design and
docs/PROVIDER_INTEGRATION_GUIDE.md how to add a provider.
"""
