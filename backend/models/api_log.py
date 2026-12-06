from extensions import db
from datetime import datetime


class ApiLog(db.Model):
    __tablename__ = "api_logs"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    method = db.Column(db.String(10), nullable=False)

    endpoint = db.Column(db.String(255), nullable=False)

    action = db.Column(db.String(100), nullable=False)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )