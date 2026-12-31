
import re
import secrets
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_connection


def register_customer(name, email, phone, password):
    if not name.strip() or not email.strip() or not phone.strip():
        raise ValueError("All fields are required.")

    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Enter a valid email address.")

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO customers (name,email,password_hash,phone) VALUES (%s,%s,%s,%s)",
                (
                    name.strip(),
                    email.strip().lower(),
                    generate_password_hash(password),
                    phone.strip()
                )
            )

            customer_id = cur.lastrowid

            account_number = "10" + "".join(
                secrets.choice("0123456789") for _ in range(10)
            )

            cur.execute(
                "INSERT INTO accounts (customer_id,account_number,balance,account_status) "
                "VALUES (%s,%s,0.00,'ACTIVE')",
                (customer_id, account_number)
            )

        conn.commit()
        return account_number

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# Record login activity

def record_login_attempt(email, role, ip_address, user_agent, status):

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO login_attempts
                (email, role, ip_address, user_agent, login_status)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                email.strip().lower(),
                role,
                ip_address,
                user_agent,
                status
            ))

        conn.commit()

    finally:
        conn.close()



# Authenticate customer or admin

def authenticate(email, password, ip_address=None, user_agent=None):

    email = email.strip().lower()

    conn = get_connection()

    try:
        with conn.cursor() as cur:

            # Check customer account
            cur.execute(
                "SELECT * FROM customers WHERE email=%s",
                (email,)
            )

            customer = cur.fetchone()

            if customer and check_password_hash(
                customer["password_hash"], password
            ):
                record_login_attempt(
                    email,
                    "CUSTOMER",
                    ip_address,
                    user_agent,
                    "SUCCESS"
                )

                return customer

            # Check admin account
            cur.execute(
                "SELECT * FROM admins WHERE email=%s",
                (email,)
            )

            admin = cur.fetchone()

            if admin and check_password_hash(
                admin["password_hash"], password
            ):
                record_login_attempt(
                    email,
                    "ADMIN",
                    ip_address,
                    user_agent,
                    "SUCCESS"
                )

                return {
                    "customer_id": admin["admin_id"],
                    "name": admin["name"],
                    "email": admin["email"],
                    "role": "admin"
                }

            # Record failed login
            record_login_attempt(
                email,
                "UNKNOWN",
                ip_address,
                user_agent,
                "FAILED"
            )

            return None

    finally:
        conn.close()

