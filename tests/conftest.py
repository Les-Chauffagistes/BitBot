import os

# Valeurs factices pour que `settings = Settings()` puisse s'instancier en CI (sans .env).
for key, value in {
    "TOKEN": "test-token",
    "BITCOIN_API_URL": "http://bitcoin.test",
    "SUPPORT_CATEGORY_ID": "1",
    "API_KEY": "test-api-key",
    "BEST_DIFF_CHANNEL_ID": "111",
    "CHAUFFAGISTES_ROLE_ID": "222",
}.items():
    os.environ.setdefault(key, value)

import pytest
from chauff_cmn.models import BestShareEvent


@pytest.fixture
def event() -> BestShareEvent:
    return BestShareEvent(
        month = "2026-12-01",
        address = "bc1qqp9zq4an6nyzhcspz2xfmkcf8rj0p6w94a5gyeu2a7rghxjhnqqsvymz5m",
        workername = "bc1qqp9zq4an6nyzhcspz2xfmkcf8rj0p6w94a5gyeu2a7rghxjhnqqsvymz5m.Heatman",
        bestdiff = 2026986.923,
        previsious_bestdiff = 1000.0,
    )
