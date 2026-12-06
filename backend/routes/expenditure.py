from datetime import datetime
from utils.helpers import paginate

from flask import Blueprint, jsonify

from extensions import db
from models.expenditure import Expenditure
from utils.helpers import (ADMIN, COMMANDER, ApiError, body, check_base_access, get_asset,
                           integer, iso, log_action, lookups, roles_required, scope_base, text)

expenditure_bp = Blueprint("expenditure", __name__)


def expenditure_json(e, bases, assets):
    a = assets.get(e.asset_id)
    return {"id": e.id, "voided": e.voided, "void_reason": e.void_reason, "asset_id": e.asset_id, "asset_name": a.name if a else None,
            "equipment_type": a.equipment_type if a else None, "base_id": e.base_id,
            "base_name": bases.get(e.base_id), "quantity": e.quantity, "reason": e.reason,
            "expenditure_date": iso(e.expenditure_date)}


@expenditure_bp.route("/expenditures", methods=["GET"])
@roles_required()
def list_expenditures(user):
    q = Expenditure.query
    base_id = scope_base(user)
    if base_id:
        q = q.filter(Expenditure.base_id == base_id)
    bases, assets = lookups()
    rows = paginate(q.order_by(Expenditure.expenditure_date.desc(), Expenditure.id.desc()))
    return jsonify([expenditure_json(e, bases, assets) for e in rows])


@expenditure_bp.route("/expenditures", methods=["POST"])
@roles_required(ADMIN, COMMANDER)
def create_expenditure(user):
    data = body()
    asset = get_asset(integer(data, "asset_id"), lock=True)
    check_base_access(user, asset.base_id)
    qty = integer(data, "quantity")
    if asset.quantity < qty:
        raise ApiError("Only %d in stock." % asset.quantity)
    asset.quantity -= qty
    row = Expenditure(asset_id=asset.id, base_id=asset.base_id, quantity=qty,
                      reason=text(data, "reason", 255), expenditure_date=datetime.utcnow())
    db.session.add(row)
    log_action("Expended %d x %s" % (qty, asset.name))
    db.session.commit()
    bases, assets = lookups()
    return jsonify(expenditure_json(row, bases, assets)), 201
