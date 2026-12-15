from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import project_root
from app.db.base import Base
from app.services.demo import seed_demo_data_if_empty


_init_lock = Lock()


@lru_cache(maxsize=1)
def _preview_snapshot():
    directory = TemporaryDirectory(prefix="kavren-preview-")
    path = Path(directory.name) / "synthetic.sqlite"
    staging = create_engine(f"sqlite:///{path}")
    try:
        Base.metadata.create_all(bind=staging)
        with Session(staging) as db:
            seed_demo_data_if_empty(db, path=project_root() / "data" / "demo_observations.csv")
    except Exception:
        directory.cleanup()
        raise
    finally:
        staging.dispose()

    read_only = create_engine(f"sqlite:///{path.as_uri()}?mode=ro&uri=true")
    return directory, read_only


def get_preview_db() -> Iterator[Session]:
    with _init_lock:
        _, engine = _preview_snapshot()
    with Session(engine) as db:
        yield db
