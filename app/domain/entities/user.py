from dataclasses import dataclass
from datetime import datetime


@dataclass
class User:
    id: int | None
    email: str
    password_salt: str
    password_hash: str
    fullname: str
    created_at: datetime
