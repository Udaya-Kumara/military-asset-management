from datetime import datetime
from utils.helpers import paginate

from flask import Blueprint, jsonify

from extensions import db
from models.assignment import Assignment
from models.asset import Asset
from models.user import User
from utils.helpers import (ADMIN, COMMANDER, ApiError, body, check_base_access, get_asset,
                           integer, iso, log_action, lookups, roles_required, scope_base)

assignment_bp = Blueprint("assignment", __name__)


def assignment_json(a, assets, users):
    asset = assets.get(a.asset_id)
    return {"id": a.id, "voided": a.voided, "void_reason": a.void_reason, "asset_id": a.asset_id, "asset_name": asset.name if asset else None,
            "equipment_type": asset.equipment_type if asset else None,
            "base_id": asset.base_id if asset else None,
            "user_id": a.user_id, "assignee": users.get(a.user_id), "quantity": a.quantity,
            "assignment_date": iso(a.assignment_date)}


@assignment_bp.route("/assignments", methods=["GET"])
@roles_required()
def list_assignments(user):
    q = Assignment.query
    base_id = scope_base(user)
    if base_id:
        q = q.join(Asset, Asset.id == Assignment.asset_id).filter(Asset.base_id == base_id)
    _, assets = lookups()
    users = {u.id: u.username for u in User.query.all()}
    rows = paginate(q.order_by(Assignment.assignment_date.desc(), Assignment.id.desc()))
    return jsonify([assignment_json(a, assets, users) for a in rows])


@assignment_bp.route("/assignments", methods=["POST"])
@roles_required(ADMIN, COMMANDER)
def create_assignment(user):
    data = body()
    asset = get_asset(integer(data, "asset_id"), lock=True)
    check_base_access(user, asset.base_id)
    assignee = db.session.get(User, integer(data, "user_id"))
    if not assignee:
        raise ApiError("That user does not exist.", 404)
    if assignee.base_id != asset.base_id:
        raise ApiError("Personnel can only be assigned assets held at their own base.")
    qty = integer(data, "quantity")
    if asset.quantity < qty:
        raise ApiError("Only %d in stock." % asset.quantity)
    asset.quantity -= qty
    row = Assignment(asset_id=asset.id, user_id=assignee.id, quantity=qty,
                     assignment_date=datetime.utcnow())
    db.session.add(row)
    log_action("Assigned %d x %s to %s" % (qty, asset.name, assignee.username))
    db.session.commit()
    _, assets = lookups()
    return jsonify(assignment_json(row, assets, {assignee.id: assignee.username})), 201
