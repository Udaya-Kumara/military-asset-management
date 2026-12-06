from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import func

from extensions import db
from models.asset import Asset
from models.assignment import Assignment
from models.expenditure import Expenditure
from models.purchase import Purchase
from models.transfer import Transfer
from utils.helpers import parse_date, roles_required, scope_base

dashboard_bp = Blueprint("dashboard", __name__)


def _total(model, date_col, is_date, base_col, base_id, etype, lo, hi):
    """Sum model.quantity for assets at base_id / of etype inside [lo, hi)."""
    q = (db.session.query(func.coalesce(func.sum(model.quantity), 0))
         .join(Asset, Asset.id == model.asset_id))
    q = q.filter(model.voided.is_(False))
    if base_id:
        q = q.filter(base_col == base_id)
    if etype:
        q = q.filter(Asset.equipment_type == etype)
    if lo is not None:
        q = q.filter(date_col >= (lo.date() if is_date else lo))
    if hi is not None:
        q = q.filter(date_col < (hi.date() if is_date else hi))
    return int(q.scalar() or 0)


def _movement(base_id, etype, lo, hi):
    return {
        "purchases": _total(Purchase, Purchase.purchase_date, True, Purchase.base_id, base_id, etype, lo, hi),
        "transfer_in": _total(Transfer, Transfer.transfer_date, False, Transfer.to_base_id, base_id, etype, lo, hi),
        "transfer_out": _total(Transfer, Transfer.transfer_date, False, Transfer.from_base_id, base_id, etype, lo, hi),
        "assigned": _total(Assignment, Assignment.assignment_date, False, Asset.base_id, base_id, etype, lo, hi),
        "expended": _total(Expenditure, Expenditure.expenditure_date, False, Expenditure.base_id, base_id, etype, lo, hi),
    }


def _net(m):
    return m["purchases"] + m["transfer_in"] - m["transfer_out"] - m["assigned"] - m["expended"]


@dashboard_bp.route("/dashboard", methods=["GET"])
@roles_required()
def dashboard(user):
    base_id = scope_base(user)
    etype = request.args.get("equipment_type") or None
    start = parse_date(request.args.get("start_date"), "start_date", default_today=False)
    end = parse_date(request.args.get("end_date"), "end_date", default_today=False)
    lo = datetime.combine(start, datetime.min.time()) if start else None
    hi = datetime.combine(end, datetime.min.time()) + timedelta(days=1) if end else None

    stock = db.session.query(func.coalesce(func.sum(Asset.quantity), 0))
    if base_id:
        stock = stock.filter(Asset.base_id == base_id)
    if etype:
        stock = stock.filter(Asset.equipment_type == etype)
    current = int(stock.scalar() or 0)

    # Closing = today's stock rewound past everything after the window.
    closing = current - (_net(_movement(base_id, etype, hi, None)) if hi else 0)
    window = _movement(base_id, etype, lo, hi)
    opening = closing - _net(window)

    by_type = db.session.query(Asset.equipment_type, func.sum(Asset.quantity)) \
        .group_by(Asset.equipment_type).order_by(Asset.equipment_type)
    if base_id:
        by_type = by_type.filter(Asset.base_id == base_id)
    return jsonify({
        "opening_balance": opening,
        **window,
        "net_movement": _net(window),
        "closing_balance": closing,
        "stock_now": current,
        "stock_by_type": [{"equipment_type": t, "quantity": int(q or 0)} for t, q in by_type],
    })
