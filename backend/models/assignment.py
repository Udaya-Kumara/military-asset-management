from extensions import db
from datetime import datetime


class Assignment(db.Model):
    __tablename__ = "assignments"

    id = db.Column(db.Integer, primary_key=True)

    asset_id = db.Column(
        db.Integer,
        db.ForeignKey("assets.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    quantity = db.Column(db.Integer, nullable=False)

    assignment_date = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    voided = db.Column(db.Boolean, nullable=False, default=False)
    void_reason = db.Column(db.String(255))
