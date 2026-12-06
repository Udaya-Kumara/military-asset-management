from datetime import date, datetime
from functools import wraps

from flask import g, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from extensions import db
from models.api_log import ApiLog
from models.asset import Asset
from models.base import Base
from models.user import User

ADMIN = "Admin"
COMMANDER = "Base Commander"
LOGISTICS = "Logistics Officer"
ROLES = (ADMIN, COMMANDER, LOGISTICS)


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def current_user():
    user = db.session.get(User, int(get_jwt_identity()))
    if not user:
        raise ApiError("Your account no longer exists. Sign in again.", 401)
    return user


def roles_required(*roles):
    """Require a valid token and, if given, one of the listed roles.
    The decorated view receives the signed-in user as its first argument."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if roles and user.role not in roles:
                raise ApiError(
                    "Your role (%s) cannot do this. Needs: %s."
                    % (user.role, ", ".join(roles)),
                    403,
                )
            return fn(user, *args, **kwargs)

        return jwt_required()(wrapper)

    return decorator


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Send a JSON object in the request body.")
    return data


def text(data, key, max_len=255, required=True):
    value = data.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ApiError("%s is required." % key)
        return None
    if not isinstance(value, str):
        raise ApiError("%s must be text." % key)
    value = value.strip()
    if len(value) > max_len:
        raise ApiError("%s must be at most %d characters." % (key, max_len))
    return value


def integer(data, key, minimum=1, required=True):
    value = data.get(key)
    if value is None or value == "":
        if required:
            raise ApiError("%s is required." % key)
        return None
    if isinstance(value, bool):
        raise ApiError("%s must be a whole number." % key)
    try:
        number = int(value)
        if isinstance(value, float) and value != number:
            raise ValueError
    except (TypeError, ValueError):
        raise ApiError("%s must be a whole number." % key)
    if number < minimum:
        raise ApiError("%s must be at least %d." % (key, minimum))
    return number


def parse_date(value, key="date", default_today=True):
    if value in (None, ""):
        if default_today:
            return date.today()
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ApiError("%s must look like YYYY-MM-DD." % key)


def get_asset(asset_id, lock=False):
    query = db.session.query(Asset).filter(Asset.id == asset_id)
    if lock:
        query = query.with_for_update()
    asset = query.first()
    if not asset:
        raise ApiError("Asset %s does not exist." % asset_id, 404)
    return asset


def get_base(base_id):
    base = db.session.get(Base, base_id)
    if not base:
        raise ApiError("Base %s does not exist." % base_id, 404)
    return base


def check_base_access(user, base_id):
    if user.role != ADMIN and user.base_id != base_id:
        raise ApiError("You can only act on your own base.", 403)


def scope_base(user):
    """Base id a list/dashboard query is limited to (None = every base)."""
    if user.role == ADMIN:
        return request.args.get("base_id", type=int)
    if user.base_id is None:
        raise ApiError("Your account is not assigned to a base.", 403)
    return user.base_id


def log_action(action):
    """Add an audit-log row to the current transaction."""
    identity = get_jwt_identity()
    db.session.add(
        ApiLog(
            user_id=int(identity) if identity else None,
            method=request.method,
            endpoint=request.path[:255],
            action=action[:100],
        )
    )


def paginate(query, default_limit=500):
    """Without ?page / ?per_page: return up to default_limit rows (unchanged behaviour).
    With them: return one page and report totals in X-Total-Count / X-Page / X-Per-Page headers."""
    if "page" not in request.args and "per_page" not in request.args:
        return query.limit(default_limit).all() if default_limit else query.all()
    page = max(request.args.get("page", 1, type=int), 1)
    per = min(max(request.args.get("per_page", 25, type=int), 1), 100)
    g.page_info = (query.order_by(None).count(), page, per)
    return query.limit(per).offset((page - 1) * per).all()


def lookups():
    bases = {b.id: b.name for b in Base.query.all()}
    assets = {a.id: a for a in Asset.query.all()}
    return bases, assets


def iso(value):
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    return value.isoformat() if value else None
