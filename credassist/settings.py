"""Reads the key, model names and search cutoff: .env first, then the PC's own variables."""
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).parents[1] / ".env"


@dataclass(frozen=True)
class Settings:
    api_key: str
    models: tuple[str, ...]
    cutoff: float


def load_settings(model: str | None = None, *, env_file: Path = ENV_FILE,
                  environ: Mapping[str, str] = os.environ) -> Settings:
    """A given model is used alone, with no backup, so it can be judged on its own."""
    values = {**environ, **{k: v for k, v in dotenv_values(env_file).items() if v}}
    needed = ["ADAPTION_API_KEY", *([] if model else ["ADAPTION_MODEL"]), "SEARCH_CUTOFF"]
    missing = [name for name in needed if not values.get(name)]
    if missing:
        raise RuntimeError(f"Missing settings: {', '.join(missing)}. See .env.example.")
    models = (model,) if model else tuple(
        dict.fromkeys(filter(None, [values["ADAPTION_MODEL"], values.get("ADAPTION_BACKUP_MODEL")])))
    return Settings(values["ADAPTION_API_KEY"], models, float(values["SEARCH_CUTOFF"]))
