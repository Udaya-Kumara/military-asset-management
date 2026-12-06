import time

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db

from models.user import User
from utils.helpers import ApiError, body, log_action, roles_required, text

auth_bp = Blueprint("auth", __name__)

MAX_FAILS, WINDOW = 5, 15 * 60
_fails = {}  # (username, ip) -> timestamps of recent failures (in memory, per process)


def _recent_fails(key):
    now = time.time()
    _fails[key] = [t for t in _fails.get(key, []) if now - t < WINDOW]
    return _fails[key]


def user_json(user):
    return {"id": user.id, "username": user.username, "role": user.role, "base_id": user.base_id}


@auth_bp.route("/login", methods=["POST"])
def login():
    data = body()
    username = text(data, "username", 100)
    password = text(data, "password", 200)
    key = (username.lower(), request.remote_addr)
    if len(_recent_fails(key)) >= MAX_FAILS:
        raise ApiError("Too many failed attempts. Try again in 15 minutes.", 429)
    user = User.query.filter_by(username=username).first()
    if not user or not check_password_hash(user.password, password):
        _recent_fails(key).append(time.time())
        raise ApiError("Invalid username or password.", 401)
    _fails.pop(key, None)
    token = create_access_token(identity=str(user.id))
    return jsonify({"message": "Login successful", "access_token": token, "user": user_json(user)})


@auth_bp.route("/me", methods=["GET"])
@roles_required()
def me(user):
    return jsonify(user_json(user))



@auth_bp.route("/change-password", methods=["POST"])
@roles_required()
def change_password(user):
    data = body()
    if not check_password_hash(user.password, text(data, "current_password", 200)):
        raise ApiError("Current password is wrong.", 403)
    new = text(data, "new_password", 200)
    if len(new) < 8:
        raise ApiError("New password must be at least 8 characters.")
    user.password = generate_password_hash(new)
    log_action("Changed own password")
    db.session.commit()
    return jsonify({"message": "Password changed."})
