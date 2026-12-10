import math
import re

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from .. import auth, db
from ..errors import HttpError, validation
from ..slug import SlugifyError, slugify
from .users import body_of

router = APIRouter()

ARTICLE_SELECT = (
    'SELECT a.id, a.slug, a.title, a.description, a.body, a."createdAt", a."updatedAt", '
    'u.username, u.bio, u.image, '
    'EXISTS (SELECT 1 FROM "_UserFollows" f WHERE f."A" = u.id AND f."B" = %(viewer)s) '
    'AS following, '
    'EXISTS (SELECT 1 FROM "_UserFavorites" fv WHERE fv."A" = a.id AND fv."B" = %(viewer)s) '
    'AS favorited, '
    '(SELECT COUNT(*) FROM "_UserFavorites" fv WHERE fv."A" = a.id) AS "favoritesCount", '
    'COALESCE((SELECT array_agg(t.name ORDER BY t.id) FROM "_ArticleToTag" at '
    'JOIN "Tag" t ON t.id = at."B" WHERE at."A" = a.id), \'{}\') AS "tagList" '
    'FROM "Article" a JOIN "User" u ON u.id = a."authorId" '
)

NOW_MS = "date_trunc('milliseconds', now() AT TIME ZONE 'utc')"


def _iso(dt) -> str:
    # JS Date#toJSON
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def _article(row: dict, viewer: int | None) -> dict:
    return {
        "slug": row["slug"],
        "title": row["title"],
        "description": row["description"],
        "body": row["body"],
        "tagList": list(row["tagList"]),
        "createdAt": _iso(row["createdAt"]),
        "updatedAt": _iso(row["updatedAt"]),
        "favorited": bool(viewer) and bool(row["favorited"]),
        "favoritesCount": int(row["favoritesCount"]),
        "author": {
            "username": row["username"],
            "bio": row["bio"],
            "image": row["image"],
            "following": bool(viewer) and bool(row["following"]),
        },
    }


_DEC = re.compile(r"[+-]?(\d+\.?\d*([eE][+-]?\d+)?|\.\d+([eE][+-]?\d+)?)")


def _js_number(value) -> float:
    """JavaScript Number(value) for a query-string value (None -> NaN)."""
    if value is None:
        return math.nan
    s = value.strip(" \t\n\r\f\v\u00a0\ufeff")
    if s == "":
        return 0.0
    if _DEC.fullmatch(s):
        return float(s)
    if s in ("Infinity", "+Infinity"):
        return math.inf
    if s == "-Infinity":
        return -math.inf
    for prefix, base in (("0x", 16), ("0o", 8), ("0b", 2)):
        if s[:2].lower() == prefix:
            try:
                return float(int(s[2:], base))
            except ValueError:
                return math.nan
    return math.nan


def _int_arg(name: str, value: float) -> int:
    if math.isinf(value) or value != int(value):
        raise HttpError(
            500, f"Argument {name}: Invalid value provided. Expected Int, provided Float.")
    return int(value)


def _page(offset: float, limit: float) -> tuple[int, int]:
    skip = _int_arg("skip", offset if offset and not math.isnan(offset) else 0)
    take = _int_arg("take", limit if limit and not math.isnan(limit) else 10)
    if skip < 0:
        raise HttpError(500, "Invalid value for skip argument: Value can only be positive, found: "
                        f"{skip}")
    return skip, take


def _list(where: str, params: dict, viewer: int | None, skip: int, take: int) -> dict:
    params = {**params, "viewer": viewer}
    count = db.one(
        f'SELECT COUNT(*) AS n FROM "Article" a JOIN "User" u ON u.id = a."authorId" WHERE {where}',
        params,
    )["n"]
    # prisma: a negative take reads backwards from the end of the ordering
    order = "DESC" if take >= 0 else "ASC"
    rows = db.all_(
        f'{ARTICLE_SELECT} WHERE {where} ORDER BY a."createdAt" {order} '
        "OFFSET %(skip)s LIMIT %(take)s",
        {**params, "skip": skip, "take": abs(take)},
    )
    if take < 0:
        rows.reverse()
    return {"articles": [_article(r, viewer) for r in rows], "articlesCount": count}


def _get(slug: str, viewer: int | None) -> dict | None:
    row = db.one(f"{ARTICLE_SELECT} WHERE a.slug = %(slug)s", {"slug": slug, "viewer": viewer})
    return _article(row, viewer) if row else None


def _connect_tags(article_id: int, tags: list) -> None:
    for tag in tags:
        if not isinstance(tag, str):
            raise HttpError(500, "Argument name: Invalid value provided. Expected String.")
        tag_id = db.one(
            'INSERT INTO "Tag" (name) VALUES (%s) ON CONFLICT (name) DO UPDATE SET name = '
            "EXCLUDED.name RETURNING id",
            (tag,),
        )["id"]
        db.run('INSERT INTO "_ArticleToTag" ("A", "B") VALUES (%s, %s) ON CONFLICT DO NOTHING',
               (article_id, tag_id))


def _slugify(title, user_id: int) -> str:
    try:
        return f"{slugify(title)}-{user_id}"
    except SlugifyError as e:
        raise HttpError(500, str(e)) from e


def _owned(slug: str, user_id: int, action: str) -> int:
    row = db.one('SELECT id, "authorId" FROM "Article" WHERE slug = %s', (slug,))
    if not row:
        raise HttpError(404, {})
    if row["authorId"] != user_id:
        raise HttpError(403, {"message": f"You are not authorized to {action} this article"})
    return row["id"]


def _undefined_msg(value) -> str:
    return "null" if value is None else "undefined"


@router.get("/articles")
def list_articles(request: Request, viewer: int | None = Depends(auth.optional)):
    q = request.query_params
    clauses = ["(u.demo = true OR (%(viewer)s::int IS NOT NULL AND u.id = %(viewer)s))"]
    params = {}
    if "author" in q:
        clauses.append("u.username = %(author)s")
        params["author"] = q["author"]
    if "tag" in q:
        clauses.append('EXISTS (SELECT 1 FROM "_ArticleToTag" at JOIN "Tag" t ON t.id = at."B" '
                       'WHERE at."A" = a.id AND t.name = %(tag)s)')
        params["tag"] = q["tag"]
    if "favorited" in q:
        clauses.append('EXISTS (SELECT 1 FROM "_UserFavorites" fv JOIN "User" fu ON fu.id = fv."B" '
                       'WHERE fv."A" = a.id AND fu.username = %(favorited)s)')
        params["favorited"] = q["favorited"]
    skip, take = _page(_js_number(q.get("offset")), _js_number(q.get("limit")))
    return _list(" AND ".join(clauses), params, viewer or None, skip, take)


@router.get("/articles/feed")
def feed(request: Request, viewer: int = Depends(auth.required)):
    q = request.query_params
    skip, take = _page(_js_number(q.get("offset")), _js_number(q.get("limit")))
    where = 'EXISTS (SELECT 1 FROM "_UserFollows" f WHERE f."A" = u.id AND f."B" = %(viewer)s)'
    return _list(where, {}, viewer, skip, take)


@router.post("/articles", status_code=201)
async def create_article(request: Request, user_id: int = Depends(auth.required)):
    body = await body_of(request)
    article = body.get("article")
    if article is None:
        raise HttpError(500, "Cannot destructure property 'title' of 'article' as it is "
                             f"{_undefined_msg(article if 'article' in body else ...)}.")
    if not isinstance(article, dict):
        article = {}
    title, description, text = (article.get(k) for k in ("title", "description", "body"))
    tags = article.get("tagList") if isinstance(article.get("tagList"), list) else []
    if not title:
        raise validation("title", "can't be blank")
    if not description:
        raise validation("description", "can't be blank")
    if not text:
        raise validation("body", "can't be blank")

    slug = _slugify(title, user_id)
    if db.one('SELECT slug FROM "Article" WHERE slug = %s', (slug,)):
        raise validation("title", "must be unique")

    row = db.one(
        'INSERT INTO "Article" (title, description, body, slug, "authorId", "createdAt", '
        f'"updatedAt") VALUES (%s, %s, %s, %s, %s, {NOW_MS}, {NOW_MS}) RETURNING id',
        (title, description, text, slug, user_id),
    )
    _connect_tags(row["id"], tags)
    return {"article": _get(slug, user_id)}


@router.get("/articles/{slug}")
def get_article(slug: str, viewer: int | None = Depends(auth.optional)):
    article = _get(slug, viewer or None)
    if not article:
        raise HttpError(404, {"errors": {"article": ["not found"]}})
    return {"article": article}


@router.put("/articles/{slug}")
async def update_article(slug: str, request: Request, user_id: int = Depends(auth.required)):
    body = await body_of(request)
    article_id = _owned(slug, user_id, "update")
    article = body.get("article")
    if article is None:
        raise HttpError(500, "Cannot read properties of "
                             f"{_undefined_msg(article if 'article' in body else ...)} "
                             "(reading 'title')")
    if not isinstance(article, dict):
        article = {}

    new_slug = None
    if article.get("title"):
        new_slug = _slugify(article["title"], user_id)
        if new_slug != slug and db.one('SELECT slug FROM "Article" WHERE slug = %s', (new_slug,)):
            raise validation("title", "must be unique")

    tags = article.get("tagList") if isinstance(article.get("tagList"), list) else []
    db.run('DELETE FROM "_ArticleToTag" WHERE "A" = %s', (article_id,))

    sets, vals = [], []
    for col in ("title", "body", "description"):
        if article.get(col):
            sets.append(f"{col} = %s")
            vals.append(article[col])
    if new_slug:
        sets.append("slug = %s")
        vals.append(new_slug)
    sets.append(f'"updatedAt" = {NOW_MS}')
    db.run(f'UPDATE "Article" SET {", ".join(sets)} WHERE id = %s', (*vals, article_id))
    _connect_tags(article_id, tags)
    return {"article": _get(new_slug or slug, user_id)}


@router.delete("/articles/{slug}")
def delete_article(slug: str, user_id: int = Depends(auth.required)):
    article_id = _owned(slug, user_id, "delete")
    db.run('DELETE FROM "Article" WHERE id = %s', (article_id,))
    return Response(status_code=204)
