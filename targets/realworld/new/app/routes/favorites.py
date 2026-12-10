from fastapi import APIRouter, Depends

from .. import auth, db
from ..errors import HttpError
from .articles import _iso

router = APIRouter()

# Unlike the other article endpoints, the old service returns the raw Prisma record here
# (id, authorId, favoritedBy, ...) with only author/tagList mapped and favorited/favoritesCount
# appended. Field order follows the Prisma model: scalars first, then included relations.
_ROW = (
    'SELECT a.id, a.slug, a.title, a.description, a.body, a."createdAt", a."updatedAt", '
    'a."authorId", '
    'COALESCE((SELECT array_agg(t.name ORDER BY t.id) FROM "_ArticleToTag" at '
    'JOIN "Tag" t ON t.id = at."B" WHERE at."A" = a.id), \'{}\') AS "tagList", '
    'u.username, u.bio, u.image, '
    'EXISTS (SELECT 1 FROM "_UserFollows" f WHERE f."A" = u.id AND f."B" = %(viewer)s) '
    'AS following '
    'FROM "Article" a JOIN "User" u ON u.id = a."authorId" WHERE a.id = %(id)s'
)

# password is deliberately left out: the old service leaks every favoriting user's hash here
_FAVORITED_BY = (
    'SELECT fu.id, fu.email, fu.username, fu.image, fu.bio, fu.demo '
    'FROM "_UserFavorites" fv JOIN "User" fu ON fu.id = fv."B" WHERE fv."A" = %s ORDER BY fu.id'
)


def _article_id(slug: str) -> int:
    row = db.one('SELECT id FROM "Article" WHERE slug = %s', (slug,))
    if not row:
        # old service leaks a Prisma stack trace here; we deliberately do not copy it
        raise HttpError(500, "article not found")
    return row["id"]


def _result(article_id: int, viewer: int) -> dict:
    row = db.one(_ROW, {"id": article_id, "viewer": viewer})
    fans = db.all_(_FAVORITED_BY, (article_id,))
    return {
        "article": {
            "id": row["id"],
            "slug": row["slug"],
            "title": row["title"],
            "description": row["description"],
            "body": row["body"],
            "createdAt": _iso(row["createdAt"]),
            "updatedAt": _iso(row["updatedAt"]),
            "authorId": row["authorId"],
            "tagList": list(row["tagList"]),
            "author": {
                "username": row["username"],
                "bio": row["bio"],
                "image": row["image"],
                "following": bool(viewer) and bool(row["following"]),
            },
            "favoritedBy": fans,
            "favorited": any(f["id"] == viewer for f in fans),
            "favoritesCount": len(fans),
        }
    }


@router.post("/articles/{slug}/favorite")
def favorite(slug: str, viewer: int = Depends(auth.required)):
    article_id = _article_id(slug)
    db.run('INSERT INTO "_UserFavorites" ("A", "B") VALUES (%s, %s) ON CONFLICT DO NOTHING',
           (article_id, viewer))
    return _result(article_id, viewer)


@router.delete("/articles/{slug}/favorite")
def unfavorite(slug: str, viewer: int = Depends(auth.required)):
    article_id = _article_id(slug)
    db.run('DELETE FROM "_UserFavorites" WHERE "A" = %s AND "B" = %s', (article_id, viewer))
    return _result(article_id, viewer)
