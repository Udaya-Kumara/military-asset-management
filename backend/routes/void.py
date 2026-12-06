"""Admin-only corrections. Voiding keeps the record (for the audit trail),
reverses its effect on stock and removes it from dashboard totals."""
from flask import Blueprint, jsonify

from extensions import db
from models.asset import Asset
from models.assignment import Assignment
from models.expenditure import Expenditure
from models.purchase import Purchase
from models.transfer import Transfer
from utils.helpers import ADMIN, ApiError, body, get_asset, log_action, roles_required, text

void_bp = Blueprint("void", __name__)


def _undo_purchase(p):
    asset = get_asset(p.asset_id, lock=True)
    if asset.quantity < p.quantity:
        raise ApiError("Cannot void: %d of this purchase has already been used or moved." % (p.quantity - asset.quantity))
    asset.quantity -= p.quantity


def _undo_transfer(t):
    source = get_asset(t.asset_id, lock=True)
    dest = (db.session.query(Asset).with_for_update()
            .filter_by(base_id=t.to_base_id, name=source.name, equipment_type=source.equipment_type).first())
    if not dest or dest.quantity < t.quantity:
        raise ApiError("Cannot void: the receiving base no longer has this stock.")
    dest.quantity -= t.quantity
    source.quantity += t.quantity


def _return_stock(row):
    get_asset(row.asset_id, lock=True).quantity += row.quantity


def _make(model, label, undo):
    def view(user, rid):
        row = db.session.get(model, rid)
        if not row:
            raise ApiError("%s %s does not exist." % (label, rid), 404)
        if row.voided:
            raise ApiError("This %s is already voided." % label, 409)
        reason = text(body(), "reason", 255)
        undo(row)
        row.voided, row.void_reason = True, reason
        log_action("Voided %s #%d: %s" % (label, rid, reason))
        db.session.commit()
        return jsonify({"message": "Voided.", "id": rid})
    view.__name__ = "void_" + label
    return roles_required(ADMIN)(view)


for path, model, label, undo in (("purchases", Purchase, "purchase", _undo_purchase),
                                 ("transfers", Transfer, "transfer", _undo_transfer),
                                 ("assignments", Assignment, "assignment", _return_stock),
                                 ("expenditures", Expenditure, "expenditure", _return_stock)):
    void_bp.add_url_rule("/%s/<int:rid>/void" % path, methods=["POST"], view_func=_make(model, label, undo))
