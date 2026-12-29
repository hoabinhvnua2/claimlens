from collections.abc import Iterator

from sqlmodel import Session, create_engine

from claimlens.config import get_settings

# Creating the engine does not connect yet; the first query does.
engine = create_engine(get_settings().database_url)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
