from typing import Annotated

from fastapi import Depends
from sqlmodel import Session

from claimlens.config import Settings, get_settings
from claimlens.db import get_session

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
