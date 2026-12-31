from datetime import datetime, timedelta
from config import Config
import re
from urllib.parse import urlparse, parse_qs
import ipaddress

def evaluate_transfer(cursor, sender_account, receiver_account, amount):
    """
    Rule-based fraud scoring.
    Insufficient balance is a hard rejection, not a risk-score rule.
    Returns (score, level, reasons).
    """
    reasons = []
    score = 0

    if amount > Config.LARGE_TRANSACTION_THRESHOLD:
        score += 30
        reasons.append(
            f"Large transaction: amount exceeds ₹{Config.LARGE_TRANSACTION_THRESHOLD:,.2f}"
        )

    rapid_since = datetime.now() - timedelta(minutes=Config.RAPID_WINDOW_MINUTES)
    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM transactions
        WHERE sender_account = %s
          AND transaction_type = 'TRANSFER'
          AND transaction_date >= %s
    """, (sender_account, rapid_since))
    rapid_count = cursor.fetchone()["total"]
    if rapid_count >= Config.RAPID_TRANSACTION_COUNT - 1:
        score += 25
        reasons.append(
            f"Rapid activity: {rapid_count + 1} transfers within "
            f"{Config.RAPID_WINDOW_MINUTES} minutes"
        )

    cursor.execute("""
        SELECT AVG(amount) AS average_amount, COUNT(*) AS total
        FROM transactions
        WHERE sender_account = %s
          AND transaction_type = 'TRANSFER'
          AND transaction_status = 'SUCCESS'
    """, (sender_account,))
    history = cursor.fetchone()
    average = history["average_amount"]
    if history["total"] >= 3 and average and float(amount) > float(average) * 3:
        score += 25
        reasons.append("Unusual amount: more than three times the customer's average transfer")

    repeat_since = datetime.now() - timedelta(hours=24)
    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM transactions
        WHERE sender_account = %s
          AND receiver_account = %s
          AND transaction_type = 'TRANSFER'
          AND transaction_date >= %s
    """, (sender_account, receiver_account, repeat_since))
    repeated = cursor.fetchone()["total"]
    if repeated >= 2:
        score += 20
        reasons.append("Repeated transfers to the same account within 24 hours")

    score = min(score, 100)
    if score >= 60:
        level = "HIGH"
    elif score >= 30:
        level = "MEDIUM"
    else:
        level = "LOW"
    return score, level, reasons

def evaluate_qr(decoded_text):
    """
    Analyse decoded QR content for potential payment fraud.

    Returns:
        score: Risk score from 0 to 100
        level: LOW, MEDIUM or HIGH
        reasons: List of detected risk signals
        details: Extracted QR information
    """

    score = 0
    reasons = []
    details = {
        "qr_type": "UNKNOWN",
        "receiver": None,
        "receiver_name": None,
        "amount": None,
        "url": None
    }

    # Check empty QR data
    if not decoded_text or not decoded_text.strip():
        return {
            "score": 0,
            "level": "UNVERIFIED",
            "reasons": ["QR code contains no readable information."],
            "details": details
        }

    decoded_text = decoded_text.strip()

    # 1. Detect UPI payment QR

    if decoded_text.lower().startswith("upi://pay"):

        details["qr_type"] = "UPI_PAYMENT"

        parsed = urlparse(decoded_text)
        params = parse_qs(parsed.query)

        receiver = params.get("pa", [None])[0]
        receiver_name = params.get("pn", [None])[0]
        amount = params.get("am", [None])[0]

        details["receiver"] = receiver
        details["receiver_name"] = receiver_name
        details["amount"] = amount

        # Validate UPI ID
        upi_pattern = r"^[A-Za-z0-9._-]{2,256}@[A-Za-z][A-Za-z0-9.-]{1,63}$"

        if not receiver:
            score += 40
            reasons.append("UPI payment destination is missing.")

        elif not re.match(upi_pattern, receiver):
            score += 40
            reasons.append("Invalid or suspicious UPI ID format.")

        # Validate payment amount
        if amount is not None:
            try:
                payment_amount = float(amount)

                if payment_amount <= 0:
                    score += 30
                    reasons.append("Invalid payment amount.")

                elif payment_amount > 100000:
                    score += 30
                    reasons.append("Unusually large QR payment amount.")

            except ValueError:
                score += 30
                reasons.append("Invalid payment amount format.")

    # 2. Detect URL-based QR codes

    elif decoded_text.lower().startswith(("http://", "https://")):

        details["qr_type"] = "URL"
        details["url"] = decoded_text

        parsed = urlparse(decoded_text)
        hostname = parsed.hostname

        if not hostname:
            score += 50
            reasons.append("Invalid website address.")

        else:
            # Check insecure HTTP
            if parsed.scheme.lower() != "https":
                score += 15
                reasons.append("Website uses an insecure HTTP connection.")

            # Check IP-based destinations
            try:
                ipaddress.ip_address(hostname)
                score += 30
                reasons.append("QR code points directly to an IP address.")

            except ValueError:
                pass

            # Check suspicious URL patterns
            if parsed.username or parsed.password:
                score += 40
                reasons.append("Website address contains suspicious login information.")

            # Check common URL shorteners
            shorteners = [
                "bit.ly",
                "tinyurl.com",
                "t.co",
                "is.gd",
                "cutt.ly"
            ]

            if hostname.lower() in shorteners:
                score += 25
                reasons.append("QR code uses a URL shortening service.")

    # 3. Unknown QR format

    else:
        details["qr_type"] = "OTHER"

        return {
            "score": 0,
            "level": "UNVERIFIED",
            "reasons": [
                "QR content is not a recognised UPI payment QR or website URL.",
                "Its safety cannot be determined using the current checks."
            ],
            "details": details
        }
    # 4. Calculate final risk level

    score = min(score, 100)

    if score >= 60:
        level = "HIGH"
    elif score >= 30:
        level = "MEDIUM"
    else:
        level = "LOW"

    if not reasons:
        reasons.append(
            "No suspicious patterns detected by the current checks. "
            "This does not guarantee that the QR code is safe."
        )

    return {
        "score": score,
        "level": level,
        "reasons": reasons,
        "details": details
    }
