from enum import IntEnum


class Role(str):
    OWNER = "owner"
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


class RoleLevel(IntEnum):
    VIEWER = 1
    ANALYST = 2
    ADMIN = 3
    OWNER = 4


ROLE_HIERARCHY: dict[str, RoleLevel] = {
    Role.VIEWER: RoleLevel.VIEWER,
    Role.ANALYST: RoleLevel.ANALYST,
    Role.ADMIN: RoleLevel.ADMIN,
    Role.OWNER: RoleLevel.OWNER,
}


def role_at_least(user_role: str, required: str) -> bool:
    return ROLE_HIERARCHY.get(user_role, RoleLevel.VIEWER) >= ROLE_HIERARCHY.get(
        required, RoleLevel.VIEWER
    )
