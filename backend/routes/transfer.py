from datetime import datetime
from utils.helpers import paginate

from flask import Blueprint, jsonify

from extensions import db
from models.asset import Asset
from models.transfer import Transfer
from utils.helpers import (ADMIN, LOGISTICS, ApiError, body, check_base_access, get_asset,
                           get_base, integer, iso, log_action, lookups, roles_required,
                           scope_base)

transfer_bp = Blueprint("transfer", __name__)


def transfer_json(t, bases, assets):
    a = assets.get(t.asset_id)
    return {"id": t.id, "voided": t.voided, "void_reason": t.void_reason, "asset_id": t.asset_id, "asset_name": a.name if a else None,
            "equipment_type": a.equipment_type if a else None,
            "from_base_id": t.from_base_id, "from_base_name": bases.get(t.from_base_id),
            "to_base_id": t.to_base_id, "to_base_name": bases.get(t.to_base_id),
            "quantity": t.quantity, "transfer_date": iso(t.transfer_date)}


@transfer_bp.route("/transfers", methods=["GET"])
@roles_required()
def list_transfers(user):
    q = Transfer.query
    base_id = scope_base(user)
    if base_id:
        q = q.filter((Transfer.from_base_id == base_id) | (Transfer.to_base_id == base_id))
    bases, assets = lookups()
    rows = paginate(q.order_by(Transfer.transfer_date.desc(), Transfer.id.desc()))
    return jsonify([transfer_json(t, bases, assets) for t in rows])


@transfer_bp.route("/transfers", methods=["POST"])
@roles_required(ADMIN, LOGISTICS)
def create_transfer(user):
    data = body()
    asset = get_asset(integer(data, "asset_id"), lock=True)
    check_base_access(user, asset.base_id)
    dest = get_base(integer(data, "to_base_id"))
    if dest.id == asset.base_id:
        raise ApiError("The destination must be a different base.")
    qty = integer(data, "quantity")
    if asset.quantity < qty:
        raise ApiError("Only %d in stock at the source base." % asset.quantity)
    target = (db.session.query(Asset).with_for_update()
              .filter_by(base_id=dest.id, name=asset.name,
                         equipment_type=asset.equipment_type).first())
    if not target:
        target = Asset(name=asset.name, equipment_type=asset.equipment_type,
                       base_id=dest.id, quantity=0)
        db.session.add(target)
    asset.quantity -= qty
    target.quantity += qty
    transfer = Transfer(asset_id=asset.id, from_base_id=asset.base_id, to_base_id=dest.id,
                        quantity=qty, transfer_date=datetime.utcnow())
    db.session.add(transfer)
    log_action("Transferred %d x %s to %s" % (qty, asset.name, dest.name))
    db.session.commit()
    bases, assets = lookups()
    return jsonify(transfer_json(transfer, bases, assets)), 201
