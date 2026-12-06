from extensions import db
from datetime import datetime


class Expenditure(db.Model):
    __tablename__ = "expenditures"

    id = db.Column(db.Integer, primary_key=True)

    asset_id = db.Column(
        db.Integer,
        db.ForeignKey("assets.id"),
        nullable=False
    )

    base_id = db.Column(
        db.Integer,
        db.ForeignKey("bases.id"),
        nullable=False
    )

    quantity = db.Column(db.Integer, nullable=False)

    reason = db.Column(db.String(255), nullable=False)

    expenditure_date = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    voided = db.Column(db.Boolean, nullable=False, default=False)
    void_reason = db.Column(db.String(255))
