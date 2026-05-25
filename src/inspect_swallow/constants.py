from pathlib import Path

from platformdirs import user_cache_dir

INSPECT_SWALLOW_CACHE_PATH = Path(user_cache_dir("inspect_swallow"))
