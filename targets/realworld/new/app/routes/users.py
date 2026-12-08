import bcrypt
from fastapi import APIRouter, Depends, Request

from .. import auth, db
from ..errors import HttpError, validation

router = APIRouter()

USER_COLS = "id, email, username, bio, image"


async def body_of(request: Request) -> dict:
    try:
        data = await request.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _trim(v):
    return v.strip() if isinstance(v, str) else v


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(10)).decode()


def with_token(user: dict) -> dict:
    return {**user, "token": auth.token_for(user["id"])}


@router.post("/users", status_code=201)
async def register(request: Request):
    user = (await body_of(request)).get("user") or {}
    email, username, password = (_trim(user.get(k)) for k in ("email", "username", "password"))
    for field, value in (("email", email), ("username", username), ("password", password)):
        if not value:
            raise validation(field, "can't be blank")

    errors = {}
    if db.one('SELECT id FROM "User" WHERE email = %s', (email,)):
        errors["email"] = ["has already been taken"]
    if db.one('SELECT id FROM "User" WHERE username = %s', (username,)):
        errors["username"] = ["has already been taken"]
    if errors:
        raise HttpError(422, {"errors": errors})

    cols, vals = ["username", "email", "password"], [username, email, _hash(password)]
    for extra in ("image", "bio"):
        if user.get(extra):
            cols.append(extra)
            vals.append(user[extra])
    row = db.one(
        f'INSERT INTO "User" ({", ".join(cols)}) VALUES ({", ".join(["%s"] * len(vals))}) '
        f"RETURNING {USER_COLS}",
        vals,
    )
    return {"user": with_token(row)}


@router.post("/users/login")
async def login(request: Request):
    payload = (await body_of(request)).get("user")
    if not isinstance(payload, dict):
        raise HttpError(500, "Cannot read properties of undefined (reading 'email')")
    email, password = _trim(payload.get("email")), _trim(payload.get("password"))
    if not email:
        raise validation("email", "can't be blank")
    if not password:
        raise validation("password", "can't be blank")

    row = db.one(f'SELECT {USER_COLS}, password FROM "User" WHERE email = %s', (email,))
    if row and bcrypt.checkpw(password.encode(), row["password"].encode()):
        return {"user": {"email": row["email"], "username": row["username"], "bio": row["bio"],
                         "image": row["image"], "token": auth.token_for(row["id"])}}
    raise HttpError(403, {"errors": {"email or password": ["is invalid"]}})


@router.get("/user")
def current_user(user_id: int = Depends(auth.required)):
    return {"user": with_token(db.one(f'SELECT {USER_COLS} FROM "User" WHERE id = %s', (user_id,)))}


@router.put("/user")
async def update_user(request: Request, user_id: int = Depends(auth.required)):
    payload = (await body_of(request)).get("user")
    if not isinstance(payload, dict):
        raise HttpError(
            500, "Cannot destructure property 'email' of 'userPayload' as it is undefined."
        )
    sets, vals = [], []
    for col in ("email", "username", "password", "image", "bio"):
        if payload.get(col):
            sets.append(f"{col} = %s")
            vals.append(_hash(payload[col]) if col == "password" else payload[col])
    if sets:
        db.run(f'UPDATE "User" SET {", ".join(sets)} WHERE id = %s', (*vals, user_id))
    return {"user": with_token(db.one(f'SELECT {USER_COLS} FROM "User" WHERE id = %s', (user_id,)))}
