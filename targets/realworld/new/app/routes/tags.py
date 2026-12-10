from fastapi import APIRouter, Depends

from .. import auth, db

router = APIRouter()


@router.get("/tags")
def get_tags(viewer: int | None = Depends(auth.optional)):
    # tags used on at least one article by a demo author (or by the viewer),
    # ordered by their total article count
    rows = db.all_(
        'SELECT t.name FROM "Tag" t '
        'LEFT JOIN (SELECT "B", COUNT(*) AS n FROM "_ArticleToTag" GROUP BY "B") c '
        'ON c."B" = t.id '
        'WHERE EXISTS (SELECT 1 FROM "_ArticleToTag" at '
        'JOIN "Article" a ON a.id = at."A" JOIN "User" u ON u.id = a."authorId" '
        'WHERE at."B" = t.id AND (u.demo = true OR (%s::int IS NOT NULL AND u.id = %s))) '
        'ORDER BY COALESCE(c.n, 0) DESC, t.id ASC LIMIT 10',
        (viewer or None, viewer or None),
    )
    return {"tags": [r["name"] for r in rows]}
