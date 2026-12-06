from flask import Blueprint, jsonify, request
from utils.helpers import paginate

from extensions import db
from models.purchase import Purchase
from utils.helpers import (ADMIN, LOGISTICS, ApiError, body, check_base_access, get_asset,
                           integer, iso, log_action, lookups, parse_date, roles_required,
                           scope_base)

purchase_bp = Blueprint("purchase", __name__)


def purchase_json(p, bases, assets):
    a = assets.get(p.asset_id)
    return {"id": p.id, "voided": p.voided, "void_reason": p.void_reason, "asset_id": p.asset_id, "asset_name": a.name if a else None,
            "equipment_type": a.equipment_type if a else None, "base_id": p.base_id,
            "base_name": bases.get(p.base_id), "quantity": p.quantity,
            "purchase_date": iso(p.purchase_date)}


@purchase_bp.route("/purchases", methods=["GET"])
@roles_required()
def list_purchases(user):
    q = Purchase.query
    base_id = scope_base(user)
    if base_id:
        q = q.filter(Purchase.base_id == base_id)
    bases, assets = lookups()
    rows = paginate(q.order_by(Purchase.purchase_date.desc(), Purchase.id.desc()))
    return jsonify([purchase_json(p, bases, assets) for p in rows])


@purchase_bp.route("/purchases", methods=["POST"])
@roles_required(ADMIN, LOGISTICS)
def create_purchase(user):
    data = body()
    asset = get_asset(integer(data, "asset_id"), lock=True)
    check_base_access(user, asset.base_id)
    given_base = integer(data, "base_id", required=False)
    if given_base is not None and given_base != asset.base_id:
        raise ApiError("That asset is not held at base %s." % given_base)
    qty = integer(data, "quantity")
    purchase = Purchase(asset_id=asset.id, base_id=asset.base_id, quantity=qty,
                        purchase_date=parse_date(data.get("purchase_date"), "purchase_date"))
    asset.quantity += qty
    db.session.add(purchase)
    log_action("Purchased %d x %s" % (qty, asset.name))
    db.session.commit()
    bases, assets = lookups()
    return jsonify(purchase_json(purchase, bases, assets)), 201
