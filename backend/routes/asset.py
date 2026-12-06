from flask import Blueprint, jsonify, request
from utils.helpers import paginate

from extensions import db
from models.asset import Asset
from utils.helpers import (ADMIN, body, get_base, integer, iso,
                           log_action, lookups, roles_required, scope_base, text)

asset_bp = Blueprint("asset", __name__)


def asset_json(a, bases):
    return {"id": a.id, "name": a.name, "equipment_type": a.equipment_type,
            "quantity": a.quantity, "status": a.status, "base_id": a.base_id,
            "base_name": bases.get(a.base_id), "created_at": iso(a.created_at)}


@asset_bp.route("/assets", methods=["GET"])
@roles_required()
def list_assets(user):
    q = Asset.query
    base_id = scope_base(user)
    if base_id:
        q = q.filter(Asset.base_id == base_id)
    if request.args.get("equipment_type"):
        q = q.filter(Asset.equipment_type == request.args["equipment_type"])
    bases, _ = lookups()
    return jsonify([asset_json(a, bases) for a in paginate(q.order_by(Asset.base_id, Asset.name), None)])


@asset_bp.route("/equipment-types", methods=["GET"])
@roles_required()
def equipment_types(user):
    rows = db.session.query(Asset.equipment_type).distinct().order_by(Asset.equipment_type)
    return jsonify([r[0] for r in rows])


@asset_bp.route("/assets", methods=["POST"])
@roles_required(ADMIN)
def create_asset(user):
    data = body()
    base = get_base(integer(data, "base_id"))
    name = text(data, "name", 100)
    etype = text(data, "equipment_type", 50)
    existing = Asset.query.filter_by(base_id=base.id, name=name, equipment_type=etype).first()
    if existing:
        from utils.helpers import ApiError
        raise ApiError("That asset already exists at this base. Record a purchase to add stock.", 409)
    asset = Asset(name=name, equipment_type=etype, base_id=base.id,
                  quantity=integer(data, "quantity", minimum=0, required=False) or 0)
    db.session.add(asset)
    log_action("Created asset %s at %s" % (name, base.name))
    db.session.commit()
    return jsonify(asset_json(asset, {base.id: base.name})), 201
