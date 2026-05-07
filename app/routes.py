from functools import wraps
from datetime import datetime
import base64
from decimal import Decimal
from io import BytesIO

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from .extensions import db
from .forms import (
    AdminUserForm,
    ContactForm,
    LoginForm,
    ProfileForm,
    RegisterForm,
    TopupForm,
    TravelEsimForm,
    WalletTopupRequestForm,
    AdminWalletAdjustmentForm,
)
from .models import TopupRequest, TravelEsimOrder, User, WalletEntry
from .catalog import (
    get_topup_product,
    get_travel_esim_plan,
    group_topup_products,
    group_travel_esim_plans,
    load_topup_catalog,
    load_travel_esim_catalog,
)
from .simguyz import SimGuyzClient

main = Blueprint("main", __name__)


def generate_topup_reference():
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    suffix = datetime.utcnow().strftime("%f")[-4:]
    return f"TOPUP-{timestamp}-{suffix}"


def generate_esim_reference():
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    suffix = datetime.utcnow().strftime("%f")[-4:]
    return f"ESIM-{timestamp}-{suffix}"


def generate_wallet_reference():
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    suffix = datetime.utcnow().strftime("%f")[-4:]
    return f"WALLET-{timestamp}-{suffix}"


def build_qr_data_uri(qr_text):
    if not qr_text:
        return None
    try:
        import qrcode
        from qrcode.image.svg import SvgPathImage
    except ImportError:
        return None

    buffer = BytesIO()
    image = qrcode.make(qr_text, image_factory=SvgPathImage, box_size=8, border=2)
    image.save(buffer)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def to_money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def current_balance():
    return to_money(current_user.wallet_balance or 0)


def add_wallet_entry(user, amount, entry_type, note="", status="Completed", reference=None):
    entry = WalletEntry(
        user_id=user.id,
        amount=to_money(amount),
        entry_type=entry_type,
        status=status,
        note=note.strip() if note else None,
        reference=reference,
    )
    db.session.add(entry)
    return entry


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("main.login"))
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


@main.route("/")
def home():
    return render_template("home.html")


@main.route("/about")
def about():
    return render_template("about.html")


@main.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        flash("Your message has been received. We will get back to you shortly.", "success")
        return redirect(url_for("main.contact"))
    return render_template("contact.html", form=form)


@main.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        user = User(
            full_name=form.full_name.data.strip(),
            company_name=form.company_name.data.strip() if form.company_name.data else None,
            phone_number=form.phone_number.data.strip() if form.phone_number.data else None,
            store_name=form.store_name.data.strip() if form.store_name.data else None,
            store_address=form.store_address.data.strip() if form.store_address.data else None,
            city=form.city.data.strip() if form.city.data else None,
            state=form.state.data.strip() if form.state.data else None,
            postal_code=form.postal_code.data.strip() if form.postal_code.data else None,
            email=form.email.data.lower().strip(),
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash("Account created successfully. Please log in.", "success")
        return redirect(url_for("main.login"))
    elif request.method == "POST":
        flash("Signup form could not be submitted. Please review the fields and try again.", "danger")
    return render_template("register.html", form=form)


@main.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower().strip()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Welcome back.", "success")
            return redirect(url_for("main.dashboard"))
        flash("Invalid email or password.", "danger")
    elif request.method == "POST":
        flash("Login form could not be submitted. Please review the fields and try again.", "danger")
    return render_template("login.html", form=form)


@main.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.home"))


@main.route("/dashboard")
@login_required
def dashboard():
    if current_user.is_admin:
        return redirect(url_for("main.admin_dashboard"))

    latest_topups = (
        TopupRequest.query.filter_by(user_id=current_user.id)
        .order_by(TopupRequest.created_at.desc())
        .limit(5)
        .all()
    )
    latest_esim_orders = (
        TravelEsimOrder.query.filter_by(user_id=current_user.id)
        .order_by(TravelEsimOrder.created_at.desc())
        .limit(5)
        .all()
    )
    latest_wallet_entries = (
        WalletEntry.query.filter_by(user_id=current_user.id)
        .order_by(WalletEntry.created_at.desc())
        .limit(8)
        .all()
    )
    esim_qr_images = {
        order.id: build_qr_data_uri(order.qr_code) for order in latest_esim_orders if order.qr_code
    }
    return render_template(
        "dashboard.html",
        latest_topups=latest_topups,
        latest_esim_orders=latest_esim_orders,
        latest_wallet_entries=latest_wallet_entries,
        esim_qr_images=esim_qr_images,
    )


@main.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        form.populate_obj(current_user)
        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("main.profile"))
    return render_template("profile.html", form=form)


@main.route("/wallet", methods=["GET", "POST"])
@login_required
def wallet():
    form = WalletTopupRequestForm()
    wallet_entries = (
        WalletEntry.query.filter_by(user_id=current_user.id)
        .order_by(WalletEntry.created_at.desc())
        .all()
    )

    if form.validate_on_submit():
        reference = generate_wallet_reference()
        add_wallet_entry(
            current_user,
            form.amount.data,
            "fund_request",
            note=form.note.data or "Customer requested wallet topup.",
            status="Pending",
            reference=reference,
        )
        db.session.commit()
        flash("Wallet add amount request submitted. Admin will review and update your balance.", "success")
        return redirect(url_for("main.wallet"))

    return render_template("wallet.html", form=form, wallet_entries=wallet_entries)


@main.route("/topup", methods=["GET", "POST"])
@login_required
def topup():
    form = TopupForm()
    catalog_products = load_topup_catalog()
    carrier_groups = group_topup_products()
    form.product_sku.choices = [
        (product.sku, product.display_label) for product in catalog_products
    ]
    carrier_counts = {}
    for product in catalog_products:
        carrier_counts[product.carrier] = carrier_counts.get(product.carrier, 0) + 1

    if form.validate_on_submit():
        product = get_topup_product(form.product_sku.data)
        if not product:
            flash("Selected topup product was not found in the catalog.", "danger")
            return render_template(
                "topup.html",
                form=form,
                catalog_products=catalog_products,
                selected_product=None,
                carrier_counts=carrier_counts,
                carrier_groups=carrier_groups,
                active_bucket="domestic",
            )

        if product.is_variable_amount:
            if form.amount.data is None:
                flash(
                    f"This product requires a custom amount between ${product.min_amount:.2f} and ${product.max_amount:.2f}.",
                    "danger",
                )
                return render_template(
                    "topup.html",
                    form=form,
                    catalog_products=catalog_products,
                    selected_product=product,
                    carrier_counts=carrier_counts,
                    carrier_groups=carrier_groups,
                    active_bucket="domestic" if (product.bucket or "").strip().upper() == "DOMESTIC" else "international",
                )
            if not (product.min_amount <= float(form.amount.data) <= product.max_amount):
                flash(
                    f"Amount must be between ${product.min_amount:.2f} and ${product.max_amount:.2f} for this product.",
                    "danger",
                )
                return render_template(
                    "topup.html",
                    form=form,
                    catalog_products=catalog_products,
                    selected_product=product,
                    carrier_counts=carrier_counts,
                    carrier_groups=carrier_groups,
                    active_bucket="domestic" if (product.bucket or "").strip().upper() == "DOMESTIC" else "international",
                )
            final_amount = form.amount.data
        else:
            final_amount = product.fixed_amount

        final_amount_money = to_money(final_amount)
        if current_balance() < final_amount_money:
            flash("Insufficient balance. Please recharge your wallet before submitting this topup.", "danger")
            return render_template(
                "topup.html",
                form=form,
                catalog_products=catalog_products,
                selected_product=product,
                carrier_counts=carrier_counts,
                carrier_groups=carrier_groups,
                active_bucket="domestic" if (product.bucket or "").strip().upper() == "DOMESTIC" else "international",
            )

        request_item = TopupRequest(
            user_id=current_user.id,
            product_sku=product.sku,
            product_title=product.title,
            network=product.carrier,
            phone_number=form.phone_number.data.strip(),
            amount=final_amount,
            reference=generate_topup_reference(),
            notes=None,
        )
        db.session.add(request_item)
        db.session.commit()
        api_client = SimGuyzClient(current_app.config)
        if api_client.is_configured:
            try:
                api_result = api_client.submit_topup(request_item)
                request_item.provider_status = api_result["provider_status"]
                request_item.external_id = api_result["external_id"]
                request_item.provider_response = api_result["response_text"]
                request_item.status = "Submitted" if api_result["ok"] else "API Error"
                if api_result["ok"]:
                    current_user.wallet_balance = current_balance() - final_amount_money
                    add_wallet_entry(
                        current_user,
                        -final_amount_money,
                        "topup_debit",
                        note=f"Wallet charged for topup {request_item.product_title or request_item.network}.",
                        reference=request_item.reference,
                    )
                db.session.commit()
                if api_result["ok"]:
                    flash("Topup request submitted successfully to SimGuyz API.", "success")
                else:
                    provider_error = api_result.get("provider_error")
                    message = "Topup saved locally, but SimGuyz API returned an error."
                    if provider_error:
                        message = f"{message} {provider_error}"
                    flash(message, "danger")
            except RuntimeError as exc:
                request_item.status = "API Error"
                request_item.provider_status = "network_error"
                request_item.provider_response = str(exc)
                db.session.commit()
                flash(f"Topup saved locally, but API call failed: {exc}", "danger")
        else:
            request_item.status = "Pending API Setup"
            request_item.provider_status = "not_configured"
            request_item.provider_response = "SimGuyz API credentials or endpoints are not configured."
            db.session.commit()
            flash("Topup saved locally. SimGuyz API is not configured yet.", "info")
        return redirect(url_for("main.dashboard"))
    selected_product = get_topup_product(form.product_sku.data) if form.product_sku.data else None
    return render_template(
        "topup.html",
        form=form,
        catalog_products=catalog_products,
        selected_product=selected_product,
        carrier_counts=carrier_counts,
        carrier_groups=carrier_groups,
        active_bucket="domestic" if selected_product and (selected_product.bucket or "").strip().upper() == "DOMESTIC" else "domestic",
    )


@main.route("/travel-esim", methods=["GET", "POST"])
@login_required
def travel_esim():
    form = TravelEsimForm()
    plans = load_travel_esim_catalog()
    country_groups = group_travel_esim_plans()
    form.plan_id.choices = [
        (plan.plan_id, plan.display_label) for plan in plans
    ]

    if form.validate_on_submit():
        plan = get_travel_esim_plan(form.plan_id.data)
        if not plan:
            flash("Selected travel eSIM plan was not found in the catalog.", "danger")
            return render_template(
                "travel_esim.html",
                form=form,
                selected_plan=None,
                country_groups=country_groups,
            )

        order = TravelEsimOrder(
            user_id=current_user.id,
            client_sku=plan.client_sku,
            plan_id=plan.plan_id,
            plan_name=plan.title,
            country=plan.country,
            iso2=plan.iso2,
            data_gb=plan.data_gb,
            validity_days=plan.validity_days,
            dealer_price=plan.dealer_price,
            user_identifier=current_user.email,
            reference=generate_esim_reference(),
        )

        plan_price = to_money(plan.dealer_price or 0)
        if current_balance() < plan_price:
            flash("Insufficient balance. Please recharge your wallet before ordering this travel eSIM.", "danger")
            return render_template(
                "travel_esim.html",
                form=form,
                selected_plan=plan,
                travel_plans=plans,
                country_groups=country_groups,
            )

        db.session.add(order)
        db.session.commit()

        api_client = SimGuyzClient(current_app.config)
        if api_client.is_configured:
            try:
                api_result = api_client.submit_esim(order)
                order.provider_status = api_result["provider_status"]
                order.external_id = api_result["external_id"]
                order.provider_response = api_result["response_text"]
                order.qr_code = api_result.get("qr_code")
                order.iccid = api_result.get("iccid")
                order.status = "Submitted" if api_result["ok"] else "API Error"
                if api_result["ok"]:
                    current_user.wallet_balance = current_balance() - plan_price
                    add_wallet_entry(
                        current_user,
                        -plan_price,
                        "esim_debit",
                        note=f"Wallet charged for travel eSIM {order.plan_name}.",
                        reference=order.reference,
                    )
                db.session.commit()
                if api_result["ok"]:
                    flash("Travel eSIM order submitted successfully to SimGuyz API.", "success")
                else:
                    provider_error = api_result.get("provider_error")
                    message = "Travel eSIM order saved locally, but SimGuyz API returned an error."
                    if provider_error:
                        message = f"{message} {provider_error}"
                    flash(message, "danger")
            except RuntimeError as exc:
                order.status = "API Error"
                order.provider_status = "network_error"
                order.provider_response = str(exc)
                db.session.commit()
                flash(f"Travel eSIM order saved locally, but API call failed: {exc}", "danger")
        else:
            order.status = "Pending API Setup"
            order.provider_status = "not_configured"
            order.provider_response = "SimGuyz API credentials or endpoints are not configured."
            db.session.commit()
            flash("Travel eSIM order saved locally. SimGuyz API is not configured yet.", "info")

        return redirect(url_for("main.dashboard"))

    selected_plan = get_travel_esim_plan(form.plan_id.data) if form.plan_id.data else None
    return render_template(
        "travel_esim.html",
        form=form,
        selected_plan=selected_plan,
        travel_plans=plans,
        country_groups=country_groups,
    )


@main.route("/activations", methods=["GET"])
@login_required
def activations():
    return redirect(url_for("main.travel_esim"))


@main.route("/admin")
@login_required
@admin_required
def admin_dashboard():
    customers = User.query.order_by(User.created_at.desc()).all()
    latest_topups = TopupRequest.query.order_by(TopupRequest.created_at.desc()).limit(12).all()
    latest_esim_orders = (
        TravelEsimOrder.query.order_by(TravelEsimOrder.created_at.desc()).limit(12).all()
    )
    pending_wallet_requests = (
        WalletEntry.query.filter_by(entry_type="fund_request", status="Pending")
        .order_by(WalletEntry.created_at.desc())
        .limit(12)
        .all()
    )
    return render_template(
        "admin_dashboard.html",
        customers=customers,
        latest_topups=latest_topups,
        latest_esim_orders=latest_esim_orders,
        pending_wallet_requests=pending_wallet_requests,
    )


@main.route("/admin/customers/<int:user_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_customer_detail(user_id):
    customer = User.query.get_or_404(user_id)
    form = AdminUserForm(obj=customer)
    wallet_form = AdminWalletAdjustmentForm(prefix="wallet")
    if form.validate_on_submit():
        form.populate_obj(customer)
        db.session.commit()
        flash("Customer profile updated.", "success")
        return redirect(url_for("main.admin_customer_detail", user_id=customer.id))
    if wallet_form.submit.data and wallet_form.validate_on_submit():
        amount = to_money(wallet_form.amount.data)
        if wallet_form.action.data == "debit" and to_money(customer.wallet_balance or 0) < amount:
            flash("Cannot debit more than the customer's current wallet balance.", "danger")
            return redirect(url_for("main.admin_customer_detail", user_id=customer.id))

        signed_amount = amount if wallet_form.action.data == "credit" else -amount
        customer.wallet_balance = to_money(customer.wallet_balance or 0) + signed_amount
        add_wallet_entry(
            customer,
            signed_amount,
            f"admin_{wallet_form.action.data}",
            note=wallet_form.note.data or f"Admin {wallet_form.action.data} applied.",
            reference=generate_wallet_reference(),
        )
        db.session.commit()
        flash("Customer wallet updated.", "success")
        return redirect(url_for("main.admin_customer_detail", user_id=customer.id))

    topups = (
        TopupRequest.query.filter_by(user_id=customer.id)
        .order_by(TopupRequest.created_at.desc())
        .all()
    )
    esim_orders = (
        TravelEsimOrder.query.filter_by(user_id=customer.id)
        .order_by(TravelEsimOrder.created_at.desc())
        .all()
    )
    wallet_entries = (
        WalletEntry.query.filter_by(user_id=customer.id)
        .order_by(WalletEntry.created_at.desc())
        .all()
    )
    esim_qr_images = {
        order.id: build_qr_data_uri(order.qr_code) for order in esim_orders if order.qr_code
    }
    return render_template(
        "admin_customer_detail.html",
        customer=customer,
        form=form,
        wallet_form=wallet_form,
        topups=topups,
        esim_orders=esim_orders,
        wallet_entries=wallet_entries,
        esim_qr_images=esim_qr_images,
    )


@main.route("/admin/topups/<int:topup_id>/status", methods=["POST"])
@login_required
@admin_required
def update_topup_status(topup_id):
    topup_item = TopupRequest.query.get_or_404(topup_id)
    status = request.form.get("status", "").strip()
    if status:
        topup_item.status = status
        db.session.commit()
        flash("Topup status updated.", "success")
    return redirect(url_for("main.admin_customer_detail", user_id=topup_item.user_id))


@main.route("/admin/esim-orders/<int:order_id>/status", methods=["POST"])
@login_required
@admin_required
def update_esim_status(order_id):
    order_item = TravelEsimOrder.query.get_or_404(order_id)
    status = request.form.get("status", "").strip()
    if status:
        order_item.status = status
        db.session.commit()
        flash("Travel eSIM status updated.", "success")
    return redirect(url_for("main.admin_customer_detail", user_id=order_item.user_id))


@main.route("/admin/wallet-requests/<int:entry_id>/<action>", methods=["POST"])
@login_required
@admin_required
def manage_wallet_request(entry_id, action):
    entry = WalletEntry.query.get_or_404(entry_id)
    if entry.entry_type != "fund_request" or entry.status != "Pending":
        flash("This wallet request is no longer pending.", "info")
        return redirect(url_for("main.admin_dashboard"))

    if action == "approve":
        entry.status = "Approved"
        entry.user.wallet_balance = to_money(entry.user.wallet_balance or 0) + to_money(entry.amount)
        add_wallet_entry(
            entry.user,
            entry.amount,
            "admin_credit",
            note=f"Approved wallet request {entry.reference or entry.id}.",
            reference=entry.reference,
        )
        db.session.commit()
        flash("Wallet request approved and balance credited.", "success")
    elif action == "reject":
        entry.status = "Rejected"
        db.session.commit()
        flash("Wallet request rejected.", "info")
    else:
        abort(400)
    return redirect(url_for("main.admin_dashboard"))
