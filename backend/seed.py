"""Create demo bases, users and stock. Safe to run more than once.
Demo passwords are for local use only: change them before deploying."""
from datetime import date, datetime, timedelta

from werkzeug.security import generate_password_hash

from app import create_app
from extensions import db
from models.asset import Asset
from models.base import Base
from models.expenditure import Expenditure
from models.purchase import Purchase
from models.user import User

BASES = [("Bangalore Base", "Bangalore"), ("Mysore Base", "Mysore"), ("Belgaum Base", "Belgaum")]
USERS = [  # username, password, role, base index (None = all bases)
    ("admin", "Admin@1234", "Admin", None),
    ("commander_blr", "Commander@1234", "Base Commander", 0),
    ("logistics_blr", "Logistics@1234", "Logistics Officer", 0),
    ("commander_mys", "Commander@1234", "Base Commander", 1),
]
STOCK = [  # name, type, base index, quantity
    ("Rifle", "Weapon", 0, 120), ("Rifle", "Weapon", 1, 60),
    ("Ammo Box", "Ammunition", 0, 800), ("Ammo Box", "Ammunition", 2, 400),
    ("Jeep", "Vehicle", 0, 15), ("Jeep", "Vehicle", 1, 8), ("Truck", "Vehicle", 2, 10),
]

app = create_app()
with app.app_context():
    if Base.query.count() == 0:
        db.session.add_all(Base(name=n, location=l) for n, l in BASES)
        db.session.commit()
    bases = Base.query.order_by(Base.id).all()

    for username, pw, role, bi in USERS:
        if not User.query.filter_by(username=username).first():
            db.session.add(User(username=username, password=generate_password_hash(pw),
                                role=role, base_id=bases[bi].id if bi is not None else None))
    for u in User.query.filter(User.email.is_(None)):
        u.email = u.username + "@example.com"  # demo addresses
    if Asset.query.count() == 0:
        for name, etype, bi, qty in STOCK:
            db.session.add(Asset(name=name, equipment_type=etype, base_id=bases[bi].id, quantity=qty))
        db.session.commit()
        # A little history so the dashboard has something to show.
        rifle = Asset.query.filter_by(name="Rifle", base_id=bases[0].id).first()
        db.session.add(Purchase(asset_id=rifle.id, base_id=rifle.base_id, quantity=20,
                                purchase_date=date.today() - timedelta(days=10)))
        rifle.quantity += 20
        db.session.add(Expenditure(asset_id=rifle.id, base_id=rifle.base_id, quantity=5,
                                   reason="Training exercise",
                                   expenditure_date=datetime.utcnow() - timedelta(days=3)))
        rifle.quantity -= 5
    db.session.commit()
    print("Seed complete. Sign in as admin / Admin@1234 (demo only).")
