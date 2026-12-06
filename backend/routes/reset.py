import os
import time

from flask import Blueprint, current_app, jsonify, request
from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.security import generate_password_hash

from extensions import db
from models.api_log import ApiLog
from models.user import User
from utils.helpers import ApiError, body, text
from utils.mail import send_mail

reset_bp = Blueprint("reset", __name__)
MAX_AGE = 3600
_hits = {}  # (identifier, ip) -> request times, in memory


def _serializer():
    return URLSafeTimedSerializer(current_app.config["JWT_SECRET_KEY"], salt="password-reset")


@reset_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    ident = text(body(), "identifier", 150)
    key, now = (ident.lower(), request.remote_addr), time.time()
    hits = [t for t in _hits.get(key, []) if now - t < 900]
    if len(hits) >= 5:
        raise ApiError("Too many requests. Try again in 15 minutes.", 429)
    _hits[key] = hits + [now]
    user = User.query.filter((User.username == ident) | (User.email == ident.lower())).first()
    if user and user.email:
        # The token carries the tail of the current password hash, so it stops
        # working as soon as the password changes (single use).
        token = _serializer().dumps({"id": user.id, "f": user.password[-12:]})
        base = os.environ.get("APP_URL", request.host_url.rstrip("/"))
        send_mail(user.email, "Reset your password",
                  "Hello %s,\n\nOpen this link within 1 hour to choose a new password:\n%s/#reset=%s\n\n"
                  "If you did not ask for this, ignore this email." % (user.username, base, token))
    # Same answer whether or not the account exists, so it cannot be used to probe usernames.
    return jsonify({"message": "If that account has an email address, a reset link is on its way."})


@reset_bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = body()
    token, new = text(data, "token", 600), text(data, "new_password", 200)
    if len(new) < 8:
        raise ApiError("New password must be at least 8 characters.")
    bad = ApiError("This reset link is invalid or has expired.")
    try:
        info = _serializer().loads(token, max_age=MAX_AGE)
    except BadSignature:
        raise bad
    user = db.session.get(User, info.get("id"))
    if not user or user.password[-12:] != info.get("f"):
        raise bad
    user.password = generate_password_hash(new)
    db.session.add(ApiLog(user_id=user.id, method=request.method, endpoint=request.path,
                          action="Password reset by email link"))
    db.session.commit()
    return jsonify({"message": "Password updated."})
