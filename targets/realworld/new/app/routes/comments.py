import math

from fastapi import APIRouter, Depends, Request

from .. import auth, db
from ..errors import HttpError, validation
from .articles import NOW_MS, _int_arg, _iso, _js_number, _undefined_msg
from .users import body_of

router = APIRouter()

_COMMENT_SELECT = (
    'SELECT c.id, c."createdAt", c."updatedAt", c.body, '
    'u.username, u.bio, u.image, '
    'EXISTS (SELECT 1 FROM "_UserFollows" f WHERE f."A" = u.id AND f."B" = %(viewer)s) '
    'AS following '
    'FROM "Comment" c JOIN "User" u ON u.id = c."authorId" '
)


def _comment(row: dict, viewer: int | None) -> dict:
    return {
        "id": row["id"],
        "createdAt": _iso(row["createdAt"]),
        "updatedAt": _iso(row["updatedAt"]),
        "body": row["body"],
        "author": {
            "username": row["username"],
            "bio": row["bio"],
            "image": row["image"],
            "following": bool(viewer) and bool(row["following"]),
        },
    }


def _comment_id(raw: str) -> int:
    value = _js_number(raw)
    if math.isnan(value):
        raise HttpError(500, "Argument id: Invalid value provided. Expected Int, provided Float.")
    return _int_arg("id", value)


@router.get("/articles/{slug}/comments")
def list_comments(slug: str, viewer: int | None = Depends(auth.optional)):
    viewer = viewer or None
    article = db.one('SELECT id FROM "Article" WHERE slug = %s', (slug,))
    if not article:
        # old service serialises {comments: undefined}, i.e. an empty object
        return {}
    rows = db.all_(
        f'{_COMMENT_SELECT} WHERE c."articleId" = %(article)s AND '
        "(u.demo = true OR (%(viewer)s::int IS NOT NULL AND u.id = %(viewer)s)) "
        "ORDER BY c.id",
        {"article": article["id"], "viewer": viewer},
    )
    return {"comments": [_comment(r, viewer) for r in rows]}


@router.post("/articles/{slug}/comments")
async def add_comment(slug: str, request: Request, user_id: int = Depends(auth.required)):
    body = await body_of(request)
    comment = body.get("comment")
    if comment is None:
        raise HttpError(500, "Cannot read properties of "
                             f"{_undefined_msg(comment if 'comment' in body else ...)} "
                             "(reading 'body')")
    text = comment.get("body") if isinstance(comment, dict) else None
    if not text:
        raise validation("body", "can't be blank")
    if not isinstance(text, str):
        raise HttpError(500, "Argument body: Invalid value provided. Expected String.")

    article = db.one('SELECT id FROM "Article" WHERE slug = %s', (slug,))
    if not article:
        # old service leaks a Prisma stack trace here; we deliberately do not copy it
        raise HttpError(500, "article not found")

    row = db.one(
        'INSERT INTO "Comment" (body, "articleId", "authorId", "createdAt", "updatedAt") '
        f"VALUES (%s, %s, %s, {NOW_MS}, {NOW_MS}) RETURNING id",
        (text, article["id"], user_id),
    )
    created = db.one(f"{_COMMENT_SELECT} WHERE c.id = %(id)s", {"id": row["id"], "viewer": user_id})
    return {"comment": _comment(created, user_id)}


@router.delete("/articles/{slug}/comments/{comment_id}")
def delete_comment(slug: str, comment_id: str, user_id: int = Depends(auth.required)):
    # the slug is ignored by the old service: any comment owned by the caller can be deleted
    cid = _comment_id(comment_id)
    row = db.one('SELECT id FROM "Comment" WHERE id = %s AND "authorId" = %s', (cid, user_id))
    if not row:
        raise HttpError(404, {})
    db.run('DELETE FROM "Comment" WHERE id = %s', (cid,))
    return {}
