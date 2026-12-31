from flask import Blueprint, render_template, request, redirect, url_for, flash, session, make_response, jsonify
from security import customer_required
from banking import (
    get_account,
    record_simple_transaction,
    transfer_money,
    get_transactions,
    get_spending_analytics,
    get_beneficiary_trust
)
import csv
import io
from fraud_detection import evaluate_qr

customer_bp = Blueprint("customer", __name__)

@customer_bp.route("/dashboard")
@customer_required
def dashboard():
    account = get_account(session["user_id"])
    transactions = get_transactions(account["account_number"])[:6] if account else []
    return render_template("dashboard.html", account=account, transactions=transactions)


@customer_bp.route("/analytics")
@customer_required
def analytics():
    account = get_account(session["user_id"])
    data = get_spending_analytics(session["user_id"])

    return render_template(
        "analytics.html",
        account=account,
        analytics=data
    )


@customer_bp.route("/deposit", methods=["GET", "POST"])
@customer_required
def deposit():
    if request.method == "POST":
        try:
            record_simple_transaction(session["user_id"], "DEPOSIT", request.form.get("amount", ""))
            flash("Deposit completed successfully.", "success")
            return redirect(url_for("customer.dashboard"))
        except Exception as exc:
            flash(str(exc), "danger")
    return render_template("deposit.html")

@customer_bp.route("/withdraw", methods=["GET", "POST"])
@customer_required
def withdraw():
    if request.method == "POST":
        try:
            record_simple_transaction(session["user_id"], "WITHDRAWAL", request.form.get("amount", ""))
            flash("Withdrawal completed successfully.", "success")
            return redirect(url_for("customer.dashboard"))
        except Exception as exc:
            flash(str(exc), "danger")
    return render_template("withdraw.html")

@customer_bp.route("/transfer", methods=["GET", "POST"])
@customer_required
def transfer():
    if request.method == "POST":
        try:
            status, score, level, reasons = transfer_money(
                session["user_id"], request.form.get("receiver_account", ""),
                request.form.get("amount", "")
            )
            if status == "SUCCESS":
                flash(f"Transfer successful. Risk score: {score} ({level}).", "success")
            elif status == "ON_HOLD":
                flash(f"High-risk transfer placed on hold. Score: {score}. Admin review required.", "warning")
            else:
                flash(f"Transfer requires additional verification. Score: {score}.", "warning")
            return redirect(url_for("customer.dashboard"))
        except Exception as exc:
            flash(str(exc), "danger")
    return render_template("transfer.html")


@customer_bp.route("/beneficiary/check", methods=["POST"])
@customer_required
def check_beneficiary():
    data = request.get_json(silent=True) or {}

    receiver_number = data.get("receiver_account", "")

    if not isinstance(receiver_number, str) or not receiver_number.strip():
        return jsonify({
            "success": False,
            "message": "Please enter a receiver account number."
        }), 400

    if len(receiver_number.strip()) > 20:
        return jsonify({
            "success": False,
            "message": "Invalid account number."
        }), 400

    try:
        result = get_beneficiary_trust(
            session["user_id"],
            receiver_number.strip()
        )

        if result["level"] in ("INVALID", "UNVERIFIED", "UNAVAILABLE"):
            return jsonify({
                "success": False,
                "message": result["reasons"][0],
                "trust": result
            }), 404

        return jsonify({
            "success": True,
            "trust": result
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to check beneficiary right now."
        }), 500


@customer_bp.route("/transactions")
@customer_required
def transactions():
    account = get_account(session["user_id"])
    rows = get_transactions(account["account_number"], request.args.get("q", ""), request.args.get("status", "")) if account else []
    return render_template("transactions.html", transactions=rows)

# QR Fraud Detection Scanner
@customer_bp.route("/qr-scanner")
@customer_required
def qr_scanner():
    return render_template("qr_scanner.html")


# QR Fraud Detection API
@customer_bp.route("/qr-scanner/analyse", methods=["POST"])
@customer_required
def analyse_qr():
    data = request.get_json(silent=True) or {}

    decoded_text = data.get("qr_data", "")

    if not isinstance(decoded_text, str) or not decoded_text.strip():
        return jsonify({
            "success": False,
            "message": "No valid QR information received."
        }), 400

    if len(decoded_text) > 5000:
        return jsonify({
            "success": False,
            "message": "QR content is too large to analyse."
        }), 400

    try:
        result = evaluate_qr(decoded_text)

        return jsonify({
            "success": True,
            "analysis": result
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to analyse this QR code."
        }), 500


@customer_bp.route("/transactions/export")
@customer_required
def export_transactions():
    account = get_account(session["user_id"])
    rows = get_transactions(account["account_number"]) if account else []
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Transaction ID","Sender","Receiver","Amount","Type","Risk Score","Status","Date"])
    for row in rows:
        writer.writerow([row["transaction_id"],row["sender_account"],row["receiver_account"],
                         row["amount"],row["transaction_type"],row["risk_score"],
                         row["transaction_status"],row["transaction_date"]])
    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = "attachment; filename=transaction_report.csv"
    response.headers["Content-Type"] = "text/csv"
    return response
