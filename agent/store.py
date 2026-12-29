"""PostgreSQL controls capacity. MongoDB keeps the conversation for review."""
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SLOTS = ("09:00", "11:00", "14:00", "16:00")


def tomorrow():
    # The booking day follows the service area even if the laptop travels.
    return datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)


def connect():
    return psycopg.connect(host="127.0.0.1", port=55439, dbname="shramii", user="sim",
                           password=(ROOT / ".local/pg_password").read_text(),
                           connect_timeout=4, autocommit=True)


def try_move(db, run, customer, tech, slot):
    """Try a real write. A prior SELECT alone would leave time for a competing write."""
    try:
        # Inside the decision transaction this creates a savepoint. A collision rolls
        # back only this attempt, so the old reservation survives and we can retry.
        with db.transaction():
            changed = db.execute("""
                UPDATE visits SET slot=%s, technician=%s, status='confirmed'
                WHERE run=%s AND customer=%s AND status='held'
                """, (slot, tech, run, customer))
            return changed.rowcount == 1
    except psycopg.errors.UniqueViolation as error:
        if error.diag.constraint_name != "one_active_slot":
            raise
        return False


def fill_waitlist(db, run, tech, day, slot):
    # All four mock customers have already agreed to any opening tomorrow.
    # The row lock stops two releases from selecting the same person.
    row = db.execute("""
        SELECT customer FROM waiting_list WHERE run=%s AND NOT booked
        ORDER BY position LIMIT 1 FOR UPDATE
        """, (run,)).fetchone()
    if not row:
        return "No one is left on the waiting list."
    customer = row[0]
    db.execute("UPDATE waiting_list SET booked=true WHERE run=%s AND customer=%s",
               (run, customer))
    db.execute("INSERT INTO visits VALUES (%s,%s,%s,%s,%s,'confirmed')",
               (run, customer, tech, day, slot))
    return f"C{customer:02} gets T{tech} at {slot} as the first eligible waiting customer."


class Store:
    def __init__(self):
        self.db = connect()
        self.mongo = MongoClient("127.0.0.1", 27039, serverSelectionTimeoutMS=3000)
        self.calls = self.mongo.shramii.calls

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()
        self.mongo.close()

    def seed(self):
        run = uuid4().hex[:12]
        day = tomorrow()
        with self.db.transaction():
            self.db.execute((DATA / "schema.sql").read_text(encoding="utf-8"))
            with self.db.cursor() as cur:
                cur.executemany("INSERT INTO technicians VALUES (%s,%s) ON CONFLICT DO NOTHING",
                                [(n, f"T{n}") for n in range(1, 4)])
                cur.executemany("INSERT INTO customers (run,id,name) VALUES (%s,%s,%s)",
                                [(run, n, f"C{n:02}") for n in range(1, 15)])
                # Three technicians each at 09, 11 and 14, then T1 at 16.
                cur.executemany("INSERT INTO visits VALUES (%s,%s,%s,%s,%s,'held')",
                                [(run, i+1, i%3+1, day, SLOTS[i//3]) for i in range(10)])
                cur.executemany("INSERT INTO waiting_list VALUES (%s,%s,%s,false)",
                                [(run, n, n-10) for n in range(11, 15)])
        return run

    def record(self, run, customer, key, reply):
        # Commit the raw event before parsing. Bad input or a model crash must
        # never erase a keypress. A missing key means the customer did not answer.
        row = self.db.execute("""
            INSERT INTO call_responses (run, customer, keypress, reply)
            SELECT run, id, %s, %s FROM customers
            WHERE run=%s AND id=%s AND NOT do_not_call RETURNING id
            """, (key, reply, run, customer)).fetchone()
        if not row:
            raise ValueError("Contact blocked or customer unknown.")
        return row[0]

    def book(self, run, customer, action, requested):
        # The caller keeps this lock through the decision, refill and outbox insert.
        tech, day, old, status = self.db.execute("""
            SELECT technician,day,slot,status FROM visits
            WHERE run=%s AND customer=%s FOR UPDATE
            """, (run, customer)).fetchone()
        if action == "opt_out":
            self.db.execute("UPDATE customers SET do_not_call=true WHERE run=%s AND id=%s",
                            (run, customer))
            return "opt_out", "Future calls blocked. Review the visit without calling.", ""
        if status != "held":
            return "handoff", "Visit already processed. Check for a duplicate response.", ""
        if action in ("cancelled", "away"):
            self.db.execute("UPDATE visits SET status=%s WHERE run=%s AND customer=%s",
                            (action, run, customer))
            why = "Customer cancelled." if action == "cancelled" else "Customer will be away. Rebook manually."
            return action, why, fill_waitlist(self.db, run, tech, day, old)
        if action == "move" and requested == old:
            return "handoff", "Requested the existing slot. Clarify the new time.", ""
        # Prefer the original technician. The unique index arbitrates every attempt.
        for candidate in sorted((1, 2, 3), key=lambda n: n != tech):
            if try_move(self.db, run, customer, candidate, requested):
                if old == requested:
                    return "confirmed", f"Original visit confirmed with T{tech} at {old}.", ""
                refill = fill_waitlist(self.db, run, tech, day, old)
                return "rescheduled", f"Requested time available with T{candidate} at {requested}.", refill
        return "handoff", "Requested time is full. Original reservation held for review.", ""

    def queue(self, doc):
        # Commit the reason and a copy for delivery in the SAME transaction as the
        # booking. No network call to MongoDB is needed to commit the reservation.
        log = doc["decision"]
        self.db.execute("UPDATE call_responses SET outcome=%s,reason=%s WHERE id=%s",
                        (log["action"], log["reason"], doc["_id"]))
        self.db.execute("INSERT INTO outbox VALUES (%s,%s)", (doc["_id"], Jsonb(doc)))

    def flush(self):
        rows = self.db.execute("SELECT call_id,document FROM outbox ORDER BY call_id").fetchall()
        for call_id, doc in rows:
            # A crash between these writes can cause a retry. The same _id makes
            # the retry harmless. Never delete the queued copy before acknowledgement.
            self.calls.replace_one({"_id": call_id}, doc, upsert=True)
            self.db.execute("DELETE FROM outbox WHERE call_id=%s", (call_id,))
        return len(rows)

    def schedule(self, run, day=None):
        return self.db.execute((DATA / "schedule.sql").read_text(encoding="utf-8"),
                               (run, day or tomorrow())).fetchall()

    def reviews(self, run):
        return list(self.calls.find({"run": run, "decision.human": True},
                                    {"customer": 1, "decision": 1}).sort("_id"))
