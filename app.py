
from flask import Flask, render_template, request, redirect, url_for, flash, session
from config import Config
from auth import register_customer, authenticate
from customer import customer_bp
from admin import admin_bp

app = Flask(__name__)
app.config.from_object(Config)

app.register_blueprint(customer_bp)
app.register_blueprint(admin_bp)


@app.route("/")
def home():
    if session.get("role") == "admin":
        return redirect(url_for("admin.dashboard"))

    if session.get("role") == "customer":
        return redirect(url_for("customer.dashboard"))

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "")
        password = request.form.get("password", "")

        # Collect login device information
        ip_address = request.remote_addr
        user_agent = request.headers.get("User-Agent", "")[:255]

        # Authenticate and record login activity
        user = authenticate(
            email,
            password,
            ip_address,
            user_agent
        )

        if user:
            session.clear()

            session["user_id"] = user["customer_id"]
            session["name"] = user["name"]
            session["email"] = user["email"]
            session["role"] = user.get("role", "customer")

            flash(f"Welcome back, {user['name']}!", "success")

            return redirect(
                url_for(
                    "admin.dashboard"
                    if session["role"] == "admin"
                    else "customer.dashboard"
                )
            )

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        try:
            account_number = register_customer(
                request.form.get("name", ""),
                request.form.get("email", ""),
                request.form.get("phone", ""),
                request.form.get("password", "")
            )

            flash(
                f"Registration successful. Your account number is {account_number}. Please log in.",
                "success"
            )

            return redirect(url_for("login"))

        except Exception as exc:
            flash(str(exc), "danger")

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()

    flash("You have been logged out.", "info")

    return redirect(url_for("login"))


@app.errorhandler(404)
def not_found(_error):
    return render_template(
        "error.html",
        code=404,
        message="Page not found."
    ), 404


@app.errorhandler(500)
def server_error(_error):
    return render_template(
        "error.html",
        code=500,
        message="Something went wrong. Please try again."
    ), 500


if __name__ == "__main__":
    app.run(debug=True)
