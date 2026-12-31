"""Create demo users and accounts. Run after schema.sql has been imported."""
from werkzeug.security import generate_password_hash
from database import get_connection

def main():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # Demo passwords: Customer@123 and Admin@123
            cur.execute("""
                INSERT INTO admins (name,email,password_hash)
                VALUES (%s,%s,%s)
                ON DUPLICATE KEY UPDATE name=VALUES(name)
            """, ("System Administrator", "admin@bankdemo.com",
                  generate_password_hash("Admin@123")))
            demos = [
                ("Aarav Sharma","aarav@bankdemo.com","9876543210","100000000001",125000),
                ("Isha Verma","isha@bankdemo.com","9876543211","100000000002",85000),
                ("Kabir Singh","kabir@bankdemo.com","9876543212","100000000003",42000),
            ]
            for name,email,phone,account,balance in demos:
                cur.execute("SELECT customer_id FROM customers WHERE email=%s", (email,))
                row = cur.fetchone()
                if row:
                    cid = row["customer_id"]
                else:
                    cur.execute("""
                        INSERT INTO customers (name,email,password_hash,phone)
                        VALUES (%s,%s,%s,%s)
                    """, (name,email,generate_password_hash("Customer@123"),phone))
                    cid = cur.lastrowid
                cur.execute("""
                    INSERT INTO accounts (customer_id,account_number,balance)
                    VALUES (%s,%s,%s)
                    ON DUPLICATE KEY UPDATE balance=VALUES(balance)
                """, (cid,account,balance))
        conn.commit()
        print("Demo data ready.")
        print("Customer: aarav@bankdemo.com / Customer@123")
        print("Admin: admin@bankdemo.com / Admin@123")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    main()
