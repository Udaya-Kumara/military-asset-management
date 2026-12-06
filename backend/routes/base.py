from flask import Blueprint, jsonify

from extensions import db
from models.base import Base
from utils.helpers import ADMIN, body, iso, log_action, roles_required, text

base_bp = Blueprint("base", __name__)


def base_json(b):
    return {"id": b.id, "name": b.name, "location": b.location, "created_at": iso(b.created_at)}


@base_bp.route("/bases", methods=["GET"])
@roles_required()
def list_bases(user):
    return jsonify([base_json(b) for b in Base.query.order_by(Base.name)])


@base_bp.route("/bases", methods=["POST"])
@roles_required(ADMIN)
def create_base(user):
    data = body()
    name = text(data, "name", 100)
    if Base.query.filter_by(name=name).first():
        from utils.helpers import ApiError
        raise ApiError("A base with that name already exists.", 409)
    base = Base(name=name, location=text(data, "location", 150))
    db.session.add(base)
    log_action("Created base %s" % name)
    db.session.commit()
    return jsonify(base_json(base)), 201
