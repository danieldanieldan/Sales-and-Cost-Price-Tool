"""Data access helpers for Foundry Datasets.

This module preserves the original function names and signatures while adding:
- Type hints
- Google-style docstrings
- In-memory caching for DataFrame readers via functools.lru_cache
"""

from __future__ import annotations

from functools import lru_cache
from typing import Final

import pandas as pd
from foundry.transforms import Dataset

# ---------------------------------------------------------------------------
# Dataset name constants (single source of truth)

DATASET_CPT_PROD: Final[str] = "cpt_prod"
DATASET_HISTORICAL_PRICING: Final[str] = "historical_pricing_catalogs_all"
DATASET_SPT_SEPARATE_INFOS_DB: Final[str] = "spt_separate_infos_production_db"
DATASET_SPT_SEPARATE_INFOS_VPS: Final[str] = "spt_separate_infos_production_vps"
DATASET_SPT_SKU_INFO: Final[str] = "spt_sku_info_production"
DATASET_SPT_REPOSITORY: Final[str] = "spt_repository"


# --------------------------------------------------------------------------

@lru_cache(maxsize=8)
def load_cpt_prod() -> pd.DataFrame:
    return Dataset.get(DATASET_CPT_PROD).read_table(format="pandas")


def get_historical_pricing_dataset() -> Dataset:
    return Dataset.get(DATASET_HISTORICAL_PRICING)


@lru_cache(maxsize=8)
def load_spt_separate_infos_production_db() -> pd.DataFrame:
    return Dataset.get(DATASET_SPT_SEPARATE_INFOS_DB).read_table(format="pandas")


@lru_cache(maxsize=8)
def load_spt_separate_infos_production_vps() -> pd.DataFrame:
    return Dataset.get(DATASET_SPT_SEPARATE_INFOS_VPS).read_table(format="pandas")


@lru_cache(maxsize=8)
def load_spt_sku_info_production() -> pd.DataFrame:
    return Dataset.get(DATASET_SPT_SKU_INFO).read_table(format="pandas")


def get_spt_repository() -> Dataset:
    return Dataset.get(DATASET_SPT_REPOSITORY)
