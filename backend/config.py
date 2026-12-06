import os
import secrets


class Config:
    # Default is SQLite so the project runs with zero setup.
    # For MySQL set DATABASE_URL, e.g.
    #   mysql+pymysql://user:password@localhost/military_asset_management
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///military_assets.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # If JWT_SECRET_KEY is not set, a random key is used and everyone is
    # logged out whenever the server restarts. Set it in production.
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or secrets.token_hex(32)
    JWT_ACCESS_TOKEN_EXPIRES = int(os.environ.get("JWT_EXPIRES_SECONDS", 8 * 3600))
