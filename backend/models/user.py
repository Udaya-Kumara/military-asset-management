from extensions import db
from datetime import datetime


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), nullable=False)

    base_id = db.Column(db.Integer, db.ForeignKey("bases.id"), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    email = db.Column(db.String(150))
