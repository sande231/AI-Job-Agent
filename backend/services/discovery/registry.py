"""
The providers this server offers (Phase 4A): Adzuna (live, needs the
server's keys) and the sample jobs. The fake provider is never listed
here and cannot be selected through the API.

A new provider is added here only after its official documentation and
terms have been reviewed and the project owner has approved it
(docs/PROVIDER_INTEGRATION_GUIDE.md).
"""

from services.discovery.providers.adzuna import AdzunaProvider
from services.discovery.providers.sample import SampleProvider

LIVE_PROVIDER_IDS = ("adzuna",)
SAMPLE_PROVIDER_ID = "sample"


def build_providers(adzuna_credentials):
    """{id: provider} for this server. adzuna_credentials: callable -> (app_id, app_key)."""
    return {
        "adzuna": AdzunaProvider(adzuna_credentials),
        SAMPLE_PROVIDER_ID: SampleProvider(),
    }


def provider_ids():
    return LIVE_PROVIDER_IDS + (SAMPLE_PROVIDER_ID,)
