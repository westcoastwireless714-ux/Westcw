import click
from flask import Flask
from sqlalchemy import inspect, text

from config import Config
from .extensions import db, login_manager, migrate


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    from . import models
    from .routes import main

    app.register_blueprint(main)
    ensure_sqlite_compatibility(app)
    register_commands(app)

    return app


def ensure_sqlite_compatibility(app):
    with app.app_context():
        from .models import TravelEsimOrder, WalletEntry

        engine = db.engine
        if engine.dialect.name != "sqlite":
            return

        inspector = inspect(engine)
        table_names = inspector.get_table_names()
        if "user" not in table_names:
            return

        if "travel_esim_order" not in table_names:
            db.metadata.create_all(bind=engine, tables=[TravelEsimOrder.__table__])
            inspector = inspect(engine)
            table_names = inspector.get_table_names()
        if "wallet_entry" not in table_names:
            db.metadata.create_all(bind=engine, tables=[WalletEntry.__table__])
            inspector = inspect(engine)
            table_names = inspector.get_table_names()

        expected_columns_by_table = {
            "user": {
                "phone_number": "ALTER TABLE user ADD COLUMN phone_number VARCHAR(30)",
                "store_name": "ALTER TABLE user ADD COLUMN store_name VARCHAR(160)",
                "store_address": "ALTER TABLE user ADD COLUMN store_address VARCHAR(255)",
                "city": "ALTER TABLE user ADD COLUMN city VARCHAR(120)",
                "state": "ALTER TABLE user ADD COLUMN state VARCHAR(120)",
                "postal_code": "ALTER TABLE user ADD COLUMN postal_code VARCHAR(20)",
                "notes": "ALTER TABLE user ADD COLUMN notes TEXT",
                "is_admin": "ALTER TABLE user ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0",
                "wallet_balance": "ALTER TABLE user ADD COLUMN wallet_balance NUMERIC(10, 2) NOT NULL DEFAULT 0",
            },
            "topup_request": {
                "product_sku": "ALTER TABLE topup_request ADD COLUMN product_sku VARCHAR(120)",
                "product_title": "ALTER TABLE topup_request ADD COLUMN product_title VARCHAR(255)",
                "provider_status": "ALTER TABLE topup_request ADD COLUMN provider_status VARCHAR(80)",
                "external_id": "ALTER TABLE topup_request ADD COLUMN external_id VARCHAR(120)",
                "provider_response": "ALTER TABLE topup_request ADD COLUMN provider_response TEXT",
            },
            "activation_request": {
                "provider_status": "ALTER TABLE activation_request ADD COLUMN provider_status VARCHAR(80)",
                "external_id": "ALTER TABLE activation_request ADD COLUMN external_id VARCHAR(120)",
                "provider_response": "ALTER TABLE activation_request ADD COLUMN provider_response TEXT",
            },
            "travel_esim_order": {
                "client_sku": "ALTER TABLE travel_esim_order ADD COLUMN client_sku VARCHAR(120)",
                "qr_code": "ALTER TABLE travel_esim_order ADD COLUMN qr_code TEXT",
                "iccid": "ALTER TABLE travel_esim_order ADD COLUMN iccid VARCHAR(120)",
                "provider_status": "ALTER TABLE travel_esim_order ADD COLUMN provider_status VARCHAR(80)",
                "external_id": "ALTER TABLE travel_esim_order ADD COLUMN external_id VARCHAR(120)",
                "provider_response": "ALTER TABLE travel_esim_order ADD COLUMN provider_response TEXT",
            },
            "wallet_entry": {
                "status": "ALTER TABLE wallet_entry ADD COLUMN status VARCHAR(30) NOT NULL DEFAULT 'Completed'",
                "reference": "ALTER TABLE wallet_entry ADD COLUMN reference VARCHAR(80)",
            },
        }

        with engine.begin() as connection:
            for table_name, expected_columns in expected_columns_by_table.items():
                if table_name not in table_names:
                    continue

                existing_columns = {
                    column["name"] for column in inspector.get_columns(table_name)
                }
                missing_columns = [
                    ddl
                    for column_name, ddl in expected_columns.items()
                    if column_name not in existing_columns
                ]
                for ddl in missing_columns:
                    connection.execute(text(ddl))


def register_commands(app):
    @app.cli.command("create-admin")
    @click.argument("email")
    def create_admin(email):
        from .models import User

        user = User.query.filter_by(email=email.lower().strip()).first()
        if not user:
            raise click.ClickException(f"No user found with email: {email}")

        user.is_admin = True
        db.session.commit()
        click.echo(f"Admin access granted to {user.email}")

    @app.cli.command("list-users")
    def list_users():
        from .models import User

        users = User.query.order_by(User.id).all()
        if not users:
            click.echo("No users found.")
            return

        for user in users:
            role = "admin" if user.is_admin else "customer"
            click.echo(f"{user.id}: {user.email} | {user.full_name} | {role}")

    @app.cli.command("set-password")
    @click.argument("email")
    @click.argument("password")
    def set_password(email, password):
        from .models import User

        user = User.query.filter_by(email=email.lower().strip()).first()
        if not user:
            raise click.ClickException(f"No user found with email: {email}")

        user.set_password(password)
        db.session.commit()
        click.echo(f"Password updated for {user.email}")
