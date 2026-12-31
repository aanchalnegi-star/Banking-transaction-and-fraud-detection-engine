
from flask import Blueprint, render_template, request, redirect, url_for, flash

from security import admin_required

from banking import (
    admin_overview,
    get_admin_alerts,
    review_transaction,
    list_customers,
    get_suspicious_login_alerts
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@admin_required
def dashboard():
    return render_template(
        "admin_dashboard.html",
        data=admin_overview(),
        alerts=get_admin_alerts()[:8]
    )


@admin_bp.route("/alerts")
@admin_required
def alerts():
    return render_template(
        "fraud_alerts.html",
        alerts=get_admin_alerts()
    )


@admin_bp.route("/login-security")
@admin_required
def login_security():
    alerts = get_suspicious_login_alerts()

    return render_template(
        "login_alerts.html",
        alerts=alerts
    )


@admin_bp.route("/review/<int:transaction_id>/<decision>", methods=["POST"])
@admin_required
def review(transaction_id, decision):
    try:
        review_transaction(transaction_id, decision.upper())

        flash(
            f"Transaction #{transaction_id} {decision.lower()}d.",
            "success"
        )

    except Exception as exc:
        flash(str(exc), "danger")

    return redirect(url_for("admin.alerts"))


@admin_bp.route("/customers")
@admin_required
def customers():
    return render_template(
        "customers.html",
        customers=list_customers()
    )
