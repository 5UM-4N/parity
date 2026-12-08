from fastapi import APIRouter, Depends

from .. import auth, db
from ..errors import HttpError

router = APIRouter()


def profile(username: str, viewer: int | None) -> dict:
    row = db.one(
        'SELECT u.username, u.bio, u.image, EXISTS (SELECT 1 FROM "_UserFollows" f '
        'WHERE f."A" = u.id AND f."B" = %s) AS following FROM "User" u WHERE u.username = %s',
        (viewer, username),
    )
    if not row:
        raise HttpError(404, {})
    row["following"] = bool(viewer) and row["following"]
    return {"profile": row}


def _target(username: str) -> int:
    row = db.one('SELECT id FROM "User" WHERE username = %s', (username,))
    if not row:
        # old service leaks a Prisma stack trace here; we deliberately do not copy it
        raise HttpError(500, "user not found")
    return row["id"]


@router.get("/profiles/{username}")
def get_profile(username: str, viewer: int | None = Depends(auth.optional)):
    return profile(username, viewer)


@router.post("/profiles/{username}/follow")
def follow(username: str, viewer: int = Depends(auth.required)):
    db.run('INSERT INTO "_UserFollows" ("A", "B") VALUES (%s, %s) ON CONFLICT DO NOTHING',
           (_target(username), viewer))
    return profile(username, viewer)


@router.delete("/profiles/{username}/follow")
def unfollow(username: str, viewer: int = Depends(auth.required)):
    db.run('DELETE FROM "_UserFollows" WHERE "A" = %s AND "B" = %s', (_target(username), viewer))
    return profile(username, viewer)
