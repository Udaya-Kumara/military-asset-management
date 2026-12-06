from extensions import db
from datetime import datetime


class Asset(db.Model):
    __tablename__ = "assets"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)

    equipment_type = db.Column(db.String(50), nullable=False)

    quantity = db.Column(db.Integer, nullable=False, default=0)

    base_id = db.Column(
        db.Integer,
        db.ForeignKey("bases.id"),
        nullable=False
    )

    status = db.Column(db.String(50), nullable=False, default="Available")

    created_at = db.Column(db.DateTime, default=datetime.utcnow)