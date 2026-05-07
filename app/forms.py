from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DecimalField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.fields import EmailField
from wtforms.validators import DataRequired, Email, EqualTo, Length, NumberRange, ValidationError

from .models import User

EMAIL_VALIDATOR = Email(check_deliverability=False)


class RegisterForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    company_name = StringField("Company Name", validators=[Length(max=120)])
    phone_number = StringField("Phone Number", validators=[Length(max=30)])
    store_name = StringField("Store Name", validators=[Length(max=160)])
    store_address = StringField("Store Address", validators=[Length(max=255)])
    city = StringField("City", validators=[Length(max=120)])
    state = StringField("State", validators=[Length(max=120)])
    postal_code = StringField("Postal Code", validators=[Length(max=20)])
    email = EmailField("Email", validators=[DataRequired(), EMAIL_VALIDATOR, Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=72)])
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create Account")

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.lower()).first():
            raise ValidationError("An account with this email already exists.")


class LoginForm(FlaskForm):
    email = EmailField("Email", validators=[DataRequired(), EMAIL_VALIDATOR, Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired(), Length(max=72)])
    submit = SubmitField("Login")


class TopupForm(FlaskForm):
    product_sku = SelectField("Topup Product", choices=[], validators=[DataRequired()])
    phone_number = StringField("Phone Number", validators=[DataRequired(), Length(max=30)])
    amount = DecimalField("Custom Amount", validators=[NumberRange(min=1)], places=2)
    submit = SubmitField("Submit Topup")


class TravelEsimForm(FlaskForm):
    plan_id = SelectField("Travel eSIM Plan", choices=[], validators=[DataRequired()])
    submit = SubmitField("Order Travel eSIM")


class ContactForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    email = EmailField("Email", validators=[DataRequired(), EMAIL_VALIDATOR, Length(max=120)])
    subject = StringField("Subject", validators=[DataRequired(), Length(max=120)])
    message = TextAreaField("Message", validators=[DataRequired(), Length(min=10, max=1000)])
    submit = SubmitField("Send Message")


class ProfileForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    company_name = StringField("Company Name", validators=[Length(max=120)])
    phone_number = StringField("Phone Number", validators=[Length(max=30)])
    store_name = StringField("Store Name", validators=[Length(max=160)])
    store_address = StringField("Store Address", validators=[Length(max=255)])
    city = StringField("City", validators=[Length(max=120)])
    state = StringField("State", validators=[Length(max=120)])
    postal_code = StringField("Postal Code", validators=[Length(max=20)])
    notes = TextAreaField("Internal Notes", validators=[Length(max=1000)])
    submit = SubmitField("Save Profile")


class AdminUserForm(ProfileForm):
    is_admin = BooleanField("Grant Admin Access")
    submit = SubmitField("Update Customer")


class WalletTopupRequestForm(FlaskForm):
    amount = DecimalField("Amount", validators=[DataRequired(), NumberRange(min=1)], places=2)
    note = TextAreaField("Note", validators=[Length(max=500)])
    submit = SubmitField("Submit Add Amount Request")


class AdminWalletAdjustmentForm(FlaskForm):
    action = SelectField(
        "Action",
        choices=[
            ("credit", "Credit Wallet"),
            ("debit", "Debit Wallet"),
        ],
        validators=[DataRequired()],
    )
    amount = DecimalField("Amount", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    note = TextAreaField("Admin Note", validators=[Length(max=500)])
    submit = SubmitField("Apply Wallet Update")
