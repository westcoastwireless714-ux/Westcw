from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    company_name = db.Column(db.String(120), nullable=True)
    phone_number = db.Column(db.String(30), nullable=True)
    store_name = db.Column(db.String(160), nullable=True)
    store_address = db.Column(db.String(255), nullable=True)
    city = db.Column(db.String(120), nullable=True)
    state = db.Column(db.String(120), nullable=True)
    postal_code = db.Column(db.String(20), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    wallet_balance = db.Column(db.Numeric(10, 2), default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    topup_requests = db.relationship("TopupRequest", backref="user", lazy=True)
    activation_requests = db.relationship("ActivationRequest", backref="user", lazy=True)
    travel_esim_orders = db.relationship("TravelEsimOrder", backref="user", lazy=True)
    wallet_entries = db.relationship("WalletEntry", backref="user", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class TopupRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    product_sku = db.Column(db.String(120), nullable=True)
    product_title = db.Column(db.String(255), nullable=True)
    network = db.Column(db.String(80), nullable=False)
    phone_number = db.Column(db.String(30), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    reference = db.Column(db.String(80), nullable=False)
    notes = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(30), default="Pending", nullable=False)
    provider_status = db.Column(db.String(80), nullable=True)
    external_id = db.Column(db.String(120), nullable=True)
    provider_response = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class ActivationRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    service_type = db.Column(db.String(80), nullable=False)
    customer_name = db.Column(db.String(120), nullable=False)
    phone_number = db.Column(db.String(30), nullable=False)
    sim_number = db.Column(db.String(50), nullable=False)
    plan_name = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(30), default="Pending", nullable=False)
    provider_status = db.Column(db.String(80), nullable=True)
    external_id = db.Column(db.String(120), nullable=True)
    provider_response = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class TravelEsimOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    client_sku = db.Column(db.String(120), nullable=True)
    plan_id = db.Column(db.String(120), nullable=False, index=True)
    plan_name = db.Column(db.String(255), nullable=False)
    country = db.Column(db.String(160), nullable=False)
    iso2 = db.Column(db.String(8), nullable=True)
    data_gb = db.Column(db.Numeric(10, 2), nullable=True)
    validity_days = db.Column(db.Integer, nullable=True)
    dealer_price = db.Column(db.Numeric(10, 2), nullable=True)
    user_identifier = db.Column(db.String(120), nullable=False)
    reference = db.Column(db.String(80), nullable=False, unique=True)
    qr_code = db.Column(db.Text, nullable=True)
    iccid = db.Column(db.String(120), nullable=True)
    status = db.Column(db.String(30), default="Pending", nullable=False)
    provider_status = db.Column(db.String(80), nullable=True)
    external_id = db.Column(db.String(120), nullable=True)
    provider_response = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class WalletEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    entry_type = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(30), default="Completed", nullable=False)
    note = db.Column(db.Text, nullable=True)
    reference = db.Column(db.String(80), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
