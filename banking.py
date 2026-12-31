import uuid
from database import get_connection
from fraud_detection import evaluate_transfer

def get_account(customer_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT a.* FROM accounts a
                WHERE a.customer_id=%s AND a.account_status='ACTIVE'
            """, (customer_id,))
            return cur.fetchone()
    finally:
        conn.close()

def record_simple_transaction(customer_id, kind, amount):
    amount = float(amount)
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM accounts WHERE customer_id=%s FOR UPDATE", (customer_id,))
            account = cur.fetchone()
            if not account:
                raise ValueError("Active account not found.")
            if kind == "WITHDRAWAL" and float(account["balance"]) < amount:
                raise ValueError("Insufficient balance.")
            new_balance = float(account["balance"]) + amount if kind == "DEPOSIT" else float(account["balance"]) - amount
            cur.execute("UPDATE accounts SET balance=%s WHERE account_id=%s", (new_balance, account["account_id"]))
            cur.execute("""
                INSERT INTO transactions
                (sender_account, receiver_account, amount, transaction_type, risk_score, transaction_status, request_key)
                VALUES (%s,%s,%s,%s,0,'SUCCESS',%s)
            """, (account["account_number"] if kind == "WITHDRAWAL" else None,
                  account["account_number"] if kind == "DEPOSIT" else None,
                  amount, kind, str(uuid.uuid4())))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def transfer_money(customer_id, receiver_number, amount):
    amount = float(amount)
    if amount <= 0:
        raise ValueError("Transfer amount must be greater than zero.")
    request_key = str(uuid.uuid4())
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM accounts WHERE customer_id=%s FOR UPDATE", (customer_id,))
            sender = cur.fetchone()
            if not sender or sender["account_status"] != "ACTIVE":
                raise ValueError("Your active account could not be found.")
            cur.execute("SELECT * FROM accounts WHERE account_number=%s FOR UPDATE", (receiver_number.strip(),))
            receiver = cur.fetchone()
            if not receiver or receiver["account_status"] != "ACTIVE":
                raise ValueError("Receiver account was not found or is inactive.")
            if sender["account_number"] == receiver["account_number"]:
                raise ValueError("You cannot transfer money to your own account.")
            if float(sender["balance"]) < amount:
                raise ValueError("Insufficient balance.")

            score, level, reasons = evaluate_transfer(
                cur, sender["account_number"], receiver["account_number"], amount
            )
            status = "SUCCESS" if level == "LOW" else ("PENDING_VERIFICATION" if level == "MEDIUM" else "ON_HOLD")

            cur.execute("""
                INSERT INTO transactions
                (sender_account,receiver_account,amount,transaction_type,risk_score,transaction_status,request_key)
                VALUES (%s,%s,%s,'TRANSFER',%s,%s,%s)
            """, (sender["account_number"], receiver["account_number"], amount,
                  score, status, request_key))
            transaction_id = cur.lastrowid

            # Only low-risk transfers move money immediately.
            if status == "SUCCESS":
                cur.execute("UPDATE accounts SET balance=balance-%s WHERE account_id=%s", (amount, sender["account_id"]))
                cur.execute("UPDATE accounts SET balance=balance+%s WHERE account_id=%s", (amount, receiver["account_id"]))

            if reasons:
                cur.execute("""
                    INSERT INTO fraud_alerts (transaction_id,risk_level,fraud_reason,review_status)
                    VALUES (%s,%s,%s,'OPEN')
                """, (transaction_id, level, "; ".join(reasons)))
        conn.commit()
        return status, score, level, reasons
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def get_transactions(account_number, search="", status=""):
    conn = get_connection()
    try:
        sql = """
            SELECT t.*, c1.name AS sender_name, c2.name AS receiver_name
            FROM transactions t
            LEFT JOIN accounts a1 ON a1.account_number=t.sender_account
            LEFT JOIN customers c1 ON c1.customer_id=a1.customer_id
            LEFT JOIN accounts a2 ON a2.account_number=t.receiver_account
            LEFT JOIN customers c2 ON c2.customer_id=a2.customer_id
            WHERE (t.sender_account=%s OR t.receiver_account=%s)
        """
        params = [account_number, account_number]
        if search:
            sql += " AND (t.transaction_id LIKE %s OR t.sender_account LIKE %s OR t.receiver_account LIKE %s)"
            params += [f"%{search}%"] * 3
        if status:
            sql += " AND t.transaction_status=%s"
            params.append(status)
        sql += " ORDER BY t.transaction_date DESC LIMIT 250"
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()

def admin_overview():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM customers")
            customers = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n, COALESCE(SUM(amount),0) AS total FROM transactions")
            totals = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS n FROM transactions WHERE transaction_status='SUCCESS'")
            success = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM transactions WHERE transaction_status IN ('FAILED','REJECTED')")
            failed = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM transactions WHERE transaction_status IN ('ON_HOLD','PENDING_VERIFICATION')")
            suspicious = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM fraud_alerts WHERE risk_level='HIGH' AND review_status='OPEN'")
            high = cur.fetchone()["n"]
            cur.execute("""
                SELECT DATE(transaction_date) AS day, COUNT(*) AS total
                FROM transactions WHERE transaction_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
                GROUP BY DATE(transaction_date) ORDER BY day
            """)
            chart = cur.fetchall()
            cur.execute("""
                SELECT t.*, f.risk_level, f.fraud_reason
                FROM transactions t LEFT JOIN fraud_alerts f ON f.transaction_id=t.transaction_id
                ORDER BY t.transaction_date DESC LIMIT 10
            """)
            recent = cur.fetchall()
        return {"customers": customers, "transactions": totals["n"], "amount": totals["total"],
                "success": success, "failed": failed, "suspicious": suspicious,
                "high": high, "chart": chart, "recent": recent}
    finally:
        conn.close()

def get_admin_alerts():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT f.*, t.sender_account, t.receiver_account, t.amount, t.transaction_date,
                       t.transaction_status
                FROM fraud_alerts f JOIN transactions t ON t.transaction_id=f.transaction_id
                ORDER BY f.created_at DESC
            """)
            return cur.fetchall()
    finally:
        conn.close()

def review_transaction(transaction_id, decision):
    if decision not in ("APPROVE", "REJECT"):
        raise ValueError("Invalid review decision.")
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT * FROM transactions WHERE transaction_id=%s FOR UPDATE
            """, (transaction_id,))
            tx = cur.fetchone()
            if not tx or tx["transaction_status"] not in ("ON_HOLD", "PENDING_VERIFICATION"):
                raise ValueError("This transaction is not awaiting review.")
            if decision == "APPROVE":
                cur.execute("SELECT * FROM accounts WHERE account_number IN (%s,%s) FOR UPDATE",
                            (tx["sender_account"], tx["receiver_account"]))
                accounts = cur.fetchall()
                by_number = {a["account_number"]: a for a in accounts}
                sender = by_number.get(tx["sender_account"])
                receiver = by_number.get(tx["receiver_account"])
                if not sender or not receiver or float(sender["balance"]) < float(tx["amount"]):
                    raise ValueError("Cannot approve: sender account has insufficient funds.")
                cur.execute("UPDATE accounts SET balance=balance-%s WHERE account_id=%s",
                            (tx["amount"], sender["account_id"]))
                cur.execute("UPDATE accounts SET balance=balance+%s WHERE account_id=%s",
                            (tx["amount"], receiver["account_id"]))
                new_status = "SUCCESS"
            else:
                new_status = "REJECTED"
            cur.execute("UPDATE transactions SET transaction_status=%s WHERE transaction_id=%s",
                        (new_status, transaction_id))
            cur.execute("UPDATE fraud_alerts SET review_status=%s WHERE transaction_id=%s",
                        ("APPROVED" if decision == "APPROVE" else "REJECTED", transaction_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def list_customers():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT c.customer_id,c.name,c.email,c.phone,c.created_at,a.account_number,a.balance
                FROM customers c LEFT JOIN accounts a ON a.customer_id=c.customer_id
                ORDER BY c.created_at DESC
            """)
            return cur.fetchall()
    finally:
        conn.close()




def get_spending_analytics(customer_id):
    """
    Calculate spending analytics using successful transactions
    belonging to the customer's active account.
    """

    conn = get_connection()

    try:
        with conn.cursor() as cur:

            # 1. Find customer's active account
            cur.execute("""
                SELECT account_number
                FROM accounts
                WHERE customer_id = %s
                  AND account_status = 'ACTIVE'
                LIMIT 1
            """, (customer_id,))

            account = cur.fetchone()

            # Return empty analytics if no active account exists
            if not account:
                return {
                    "received": 0.0,
                    "spent": 0.0,
                    "transaction_count": 0,
                    "monthly": []
                }

            account_number = account["account_number"]

            # 2. Calculate lifetime received and spent amounts
            cur.execute("""
                SELECT

                    COALESCE(SUM(
                        CASE
                            WHEN receiver_account = %s
                            THEN amount
                            ELSE 0
                        END
                    ), 0) AS received,

                    COALESCE(SUM(
                        CASE
                            WHEN sender_account = %s
                            THEN amount
                            ELSE 0
                        END
                    ), 0) AS spent,

                    COUNT(*) AS transaction_count

                FROM transactions

                WHERE transaction_status = 'SUCCESS'
                  AND (
                      sender_account = %s
                      OR receiver_account = %s
                  )

            """, (
                account_number,
                account_number,
                account_number,
                account_number
            ))

            summary = cur.fetchone()

            # 3. Calculate monthly transaction breakdown
            cur.execute("""
                SELECT

                    MIN(
                        DATE_FORMAT(
                            transaction_date, '%%b %%Y'
                        )
                    ) AS month_label,

                    COALESCE(SUM(
                        CASE
                            WHEN receiver_account = %s
                            THEN amount
                            ELSE 0
                        END
                    ), 0) AS received,

                    COALESCE(SUM(
                        CASE
                            WHEN sender_account = %s
                            THEN amount
                            ELSE 0
                        END
                    ), 0) AS spent

                FROM transactions

                WHERE transaction_status = 'SUCCESS'

                  AND (
                      sender_account = %s
                      OR receiver_account = %s
                  )

                  AND transaction_date >=
                      DATE_SUB(CURDATE(), INTERVAL 6 MONTH)

                GROUP BY
                    YEAR(transaction_date),
                    MONTH(transaction_date)

                ORDER BY
                    YEAR(transaction_date),
                    MONTH(transaction_date)

            """, (
                account_number,
                account_number,
                account_number,
                account_number
            ))

            monthly = cur.fetchall()

            # 4. Prepare final analytics response
            return {
                "received": float(summary["received"] or 0),
                "spent": float(summary["spent"] or 0),

                "transaction_count": int(
                    summary["transaction_count"] or 0
                ),

                "monthly": [
                    {
                        "month": row["month_label"],
                        "received": float(row["received"] or 0),
                        "spent": float(row["spent"] or 0)
                    }
                    for row in monthly
                ]
            }

    finally:
        conn.close()


def get_beneficiary_trust(customer_id, receiver_number):
    """
    Calculate a simple, explainable beneficiary familiarity score.
    This is a demo heuristic, not proof that an account is safe.
    """

    receiver_number = receiver_number.strip()

    conn = get_connection()

    try:
        with conn.cursor() as cur:

            # 1. Get the customer's active sender account
            cur.execute("""
                SELECT account_number
                FROM accounts
                WHERE customer_id = %s
                  AND account_status = 'ACTIVE'
            """, (customer_id,))

            sender = cur.fetchone()

            if not sender:
                return {
                    "score": 0,
                    "level": "UNAVAILABLE",
                    "reasons": ["Your active account was not found."]
                }

            sender_number = sender["account_number"]

            if sender_number == receiver_number:
                return {
                    "score": 0,
                    "level": "INVALID",
                    "reasons": ["You cannot add your own account as a beneficiary."]
                }

            # 2. Check whether receiver account exists and is active
            cur.execute("""
                SELECT account_number, created_at
                FROM accounts
                WHERE account_number = %s
                  AND account_status = 'ACTIVE'
            """, (receiver_number,))

            receiver = cur.fetchone()

            if not receiver:
                return {
                    "score": 0,
                    "level": "UNVERIFIED",
                    "reasons": [
                        "Receiver account was not found or is inactive."
                    ]
                }

            score = 30
            reasons = [
                "Receiver account exists and is active."
            ]

            # 3. Count previous successful transfers to this receiver
            cur.execute("""
                SELECT COUNT(*) AS transfer_count
                FROM transactions
                WHERE sender_account = %s
                  AND receiver_account = %s
                  AND transaction_type = 'TRANSFER'
                  AND transaction_status = 'SUCCESS'
            """, (sender_number, receiver_number))

            history = cur.fetchone()
            previous_transfers = history["transfer_count"]

            if previous_transfers >= 5:
                score += 50
                reasons.append(
                    "You have successfully transferred to this account 5 or more times."
                )
            elif previous_transfers >= 2:
                score += 35
                reasons.append(
                    "You have successfully transferred to this account before."
                )
            elif previous_transfers == 1:
                score += 20
                reasons.append(
                    "You have one previous successful transfer to this account."
                )
            else:
                reasons.append(
                    "This is your first recorded transfer to this account."
                )

            # 4. Check receiver account age
            cur.execute("""
                SELECT DATEDIFF(CURDATE(), DATE(created_at)) AS account_age
                FROM accounts
                WHERE account_number = %s
            """, (receiver_number,))

            age_data = cur.fetchone()
            account_age = age_data["account_age"] or 0

            if account_age >= 90:
                score += 20
                reasons.append(
                    "Receiver account has been active for at least 90 days."
                )
            else:
                reasons.append(
                    "Receiver account is less than 90 days old."
                )

            score = min(score, 100)

            # 5. Assign familiarity level
            if score >= 75:
                level = "HIGH"
            elif score >= 50:
                level = "MEDIUM"
            else:
                level = "LOW"

            return {
                "score": score,
                "level": level,
                "previous_transfers": previous_transfers,
                "account_age_days": account_age,
                "reasons": reasons
            }

    finally:
        conn.close()

def get_suspicious_login_alerts():
    """
    Detect repeated failed login attempts from the same IP
    address within the last 10 minutes.
    """

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    ip_address,
                    COUNT(*) AS failed_attempts,
                    MAX(attempted_at) AS last_attempt,
                    COUNT(DISTINCT email) AS affected_accounts
                FROM login_attempts
                WHERE login_status = 'FAILED'
                  AND ip_address IS NOT NULL
                  AND attempted_at >= NOW() - INTERVAL 10 MINUTE
                GROUP BY ip_address
                HAVING COUNT(*) >= 3
                ORDER BY failed_attempts DESC
            """)

            alerts = cur.fetchall()

            for alert in alerts:
                if alert["failed_attempts"] >= 5:
                    alert["risk_level"] = "HIGH"
                else:
                    alert["risk_level"] = "MEDIUM"

            return alerts

    finally:
        conn.close()
