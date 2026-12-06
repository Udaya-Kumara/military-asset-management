from flask import Blueprint, jsonify
from utils.helpers import paginate
from werkzeug.security import generate_password_hash

from extensions import db
from models.api_log import ApiLog
from models.user import User
from utils.helpers import (ADMIN, COMMANDER, ROLES, ApiError, body, get_base, integer, iso,
                           log_action, lookups, roles_required, text)

admin_bp = Blueprint("admin", __name__)


def user_row(u, bases):
    return {"id": u.id, "email": u.email, "username": u.username, "role": u.role, "base_id": u.base_id,
            "base_name": bases.get(u.base_id), "created_at": iso(u.created_at)}


@admin_bp.route("/users", methods=["GET"])
@roles_required(ADMIN)
def list_users(user):
    bases, _ = lookups()
    return jsonify([user_row(u, bases) for u in paginate(User.query.order_by(User.username), None)])


@admin_bp.route("/users", methods=["POST"])
@roles_required(ADMIN)
def create_user(user):
    data = body()
    username = text(data, "username", 100)
    password = text(data, "password", 200)
    role = text(data, "role", 50)
    email = text(data, "email", 150, required=False)
    if email:
        email = email.lower()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ApiError("Enter a valid email address.")
        if User.query.filter_by(email=email).first():
            raise ApiError("That email is already used.", 409)
    if len(password) < 8:
        raise ApiError("Password must be at least 8 characters.")
    if role not in ROLES:
        raise ApiError("role must be one of: %s." % ", ".join(ROLES))
    base_id = integer(data, "base_id", required=(role != ADMIN))
    if base_id:
        get_base(base_id)
    if User.query.filter_by(username=username).first():
        raise ApiError("That username is taken.", 409)
    new = User(username=username, password=generate_password_hash(password),
               role=role, base_id=base_id, email=email)
    db.session.add(new)
    log_action("Created user %s (%s)" % (username, role))
    db.session.commit()
    bases, _ = lookups()
    return jsonify(user_row(new, bases)), 201


@admin_bp.route("/assignees", methods=["GET"])
@roles_required(ADMIN, COMMANDER)
def assignees(user):
    q = User.query
    if user.role != ADMIN:
        q = q.filter(User.base_id == user.base_id)
    return jsonify([{"id": u.id, "username": u.username, "role": u.role, "base_id": u.base_id}
                    for u in q.filter(User.base_id.isnot(None)).order_by(User.username)])


@admin_bp.route("/logs", methods=["GET"])
@roles_required(ADMIN)
def list_logs(user):
    names = {u.id: u.username for u in User.query.all()}
    rows = paginate(ApiLog.query.order_by(ApiLog.id.desc()), 300)
    return jsonify([{"id": r.id, "username": names.get(r.user_id), "method": r.method,
                     "endpoint": r.endpoint, "action": r.action, "created_at": iso(r.created_at)}
                    for r in rows])
