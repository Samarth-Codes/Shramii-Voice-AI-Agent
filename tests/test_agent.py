"""Run with python -m unittest -v. Requires the private PostgreSQL and MongoDB."""
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
from threading import Barrier
import unittest

from agent.details import Details, chain
from agent.graph import build, execute
from agent.knowledge import ROWS, retrieve
from agent.store import DATA, ROOT, Store, connect, try_move


def cli(*args):
    # Exercise the same process entry point as the demo. No in-memory DB substitute.
    output = subprocess.check_output([sys.executable, "-m", "agent", *args, "--json"],
                                     cwd=ROOT, encoding="utf-8", timeout=120)
    return json.loads(output)


class Assignment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        demo = cli("demo")
        cls.run_id = demo["run"]
        cls.docs = {doc["customer"]: doc for doc in demo["calls"]}
        cls.store = Store()
        cls.addClassCleanup(cls.store.__exit__, None, None, None)
        print(f"\nCLI demo run {cls.run_id} | {demo['day']} | {demo['schedule']}", flush=True)
        for n, doc in cls.docs.items():
            log = doc["decision"]
            print(n, log["action"], log["reason"], log["refill"], flush=True)

    def visit(self, customer):
        return self.store.db.execute("SELECT status,slot FROM visits WHERE run=%s AND customer=%s",
                                     (self.run_id, customer)).fetchone()

    def test_01_wrong_key(self):
        doc = self.docs[1]
        self.assertEqual(doc["key"], "7")
        self.assertEqual(doc["decision"]["action"], "invalid_key")
        self.assertEqual(doc["path"], ["calling", "decision"])
        self.assertEqual(self.visit(1), ("held", "09:00"))

    def test_02_no_answer(self):
        self.assertIsNone(self.docs[2]["key"])
        self.assertEqual(self.docs[2]["decision"]["action"], "no_answer")
        self.assertEqual(self.visit(2)[0], "held")

    def test_03_changed_mind(self):
        # A later sentence overrides the key. Only the waiting customer may dispatch.
        self.assertEqual(self.docs[3]["decision"]["action"], "away")
        self.assertEqual(self.visit(3)[0], "away")
        self.assertEqual(self.visit(11), ("confirmed", "09:00"))
        self.assertIn("human", self.docs[3]["path"])

    def test_04_vague_time(self):
        self.assertTrue(self.docs[4]["details"]["uncertain"])
        self.assertIn("unclear", self.docs[4]["decision"]["reason"])
        self.assertEqual(self.visit(4)[0], "held")

    def test_05_full_slot_preserves_prior_visit(self):
        self.assertEqual(self.docs[5]["details"]["slot"], "09:00")
        self.assertIn("full", self.docs[5]["decision"]["reason"])
        self.assertEqual(self.visit(5), ("held", "11:00"))

    def test_06_burning_smell(self):
        self.assertTrue(self.docs[6]["details"]["urgent"])
        self.assertEqual(self.docs[6]["decision"]["review"], "open")
        self.assertEqual(self.visit(6)[0], "held")

    def test_07_unknown_price(self):
        doc = self.docs[7]
        self.assertEqual(doc["path"], ["calling", "detail", "rag", "decision", "human"])
        self.assertIsNone(doc["answer"]["source"])
        self.assertIn("don't know", doc["answer"]["answer"])
        self.assertNotIn("299", doc["answer"]["answer"])

    def test_08_do_not_call(self):
        self.assertEqual(self.docs[8]["decision"]["action"], "opt_out")
        # A second contact attempt must fail before another call is recorded.
        with self.assertRaisesRegex(ValueError, "blocked"):
            self.store.record(self.run_id, 8, "1", "retry")
        self.assertEqual(self.visit(8)[0], "held")

    def test_09_cancel_and_fifo(self):
        self.assertEqual(self.visit(9)[0], "cancelled")
        self.assertEqual(self.visit(12), ("confirmed", "14:00"))
        self.assertEqual(self.store.schedule(self.run_id), [
            ("T1", "16:00", "C10"), ("T3", "09:00", "C11"), ("T3", "14:00", "C12")])

    def test_10_hindi_and_retrieval(self):
        self.assertEqual(self.docs[10]["details"]["landmark"], "मंदिर")
        self.assertEqual(self.docs[10]["answer"]["source"], "PRICE-1")
        self.assertIn("₹299", self.docs[10]["answer"]["answer"])
        self.assertEqual(retrieve("How can I pay?")["source"], "FAQ-2")
        self.assertIsNone(retrieve("Visit fee and repair cost?")["source"])

    def test_11_fresh_process_and_storage(self):
        # The original CLI has exited. Read through a second process, then verify
        # the two databases independently, including the exact raw inputs.
        result = cli("show", "--run", self.run_id, "--customer", "10")
        self.assertEqual(result["document"], self.docs[10])
        self.assertEqual([row["customer"] for row in result["reviews"]], [3,4,5,6,7,8])
        rows = self.store.db.execute("""
            SELECT customer,keypress,reply,outcome FROM call_responses
            WHERE run=%s ORDER BY customer""", (self.run_id,)).fetchall()
        self.assertEqual(len(rows), 10)
        self.assertEqual(self.store.calls.count_documents({"run": self.run_id}), 10)
        for n, key, reply, action in rows:
            doc = self.docs[n]
            self.assertEqual((key, reply, action), (doc["key"], doc["reply"], doc["decision"]["action"]))
            self.assertEqual(self.store.calls.find_one({"_id": doc["_id"]}), doc)

    def test_12_race(self):
        run = self.store.seed()
        gate = Barrier(2, timeout=15)

        def compete(customer):
            # Two connections, different visits, same initially empty T2/16:00.
            # The barrier starts both writes together. Only one commit can win.
            with connect() as db, db.transaction():
                gate.wait()
                return try_move(db, run, customer, 2, "16:00")

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(compete, [1, 2]))
        self.assertCountEqual(results, [True, False])
        rows = self.store.db.execute("""
            SELECT customer FROM visits WHERE run=%s AND technician=2 AND slot='16:00'
            AND status IN ('held','confirmed')""", (run,)).fetchall()
        self.assertEqual(len(rows), 1)
        print("Race", run, "committed", results, "occupants", rows, flush=True)

    def test_13_available_reschedule(self):
        result = cli("call", "--key", "3", "--reply", "एसी खराब है, बैंक के पास, 4 बजे")
        self.assertEqual(result["calls"][0]["decision"]["action"], "rescheduled")
        self.assertEqual(result["schedule"], [["T1", "09:00", "C11"], ["T2", "16:00", "C01"]])

    def test_14_rollback(self):
        run = self.store.seed()
        # Force an exception after refill. Neither half of the change may survive.
        with self.assertRaisesRegex(RuntimeError, "rollback"):
            with self.store.db.transaction():
                self.store.book(run, 1, "cancelled", None)
                raise RuntimeError("rollback")
        self.assertFalse(self.store.schedule(run))
        self.assertEqual(self.store.db.execute(
            "SELECT count(*) FROM waiting_list WHERE run=%s AND NOT booked", (run,)).fetchone(), (4,))

    def test_15_training_examples(self):
        examples = (DATA / "training.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(examples), 10)
        model = chain()
        for line in examples:
            example = json.loads(line)
            expected = Details.model_validate(example["output"])
            self.assertEqual(model.invoke({"reply": example["input"]}), expected)

    def test_16_outbox_replay(self):
        # Requeue the exact same saved event to reproduce a lost acknowledgement.
        with self.store.db.transaction():
            self.store.queue(self.docs[10])
        self.assertGreaterEqual(self.store.flush(), 1)
        self.assertEqual(self.store.calls.count_documents({"run": self.run_id}), 10)

    def test_17_missing_fields(self):
        store = self.store
        doc = execute(store, build(store), store.seed(), 1, "1", "Washer leaking")
        self.assertIn("Missing", doc["decision"]["reason"])
        self.assertTrue(doc["decision"]["human"])

    def test_18_price_follows_evidence(self):
        # Change one in-memory source temporarily. The answer must follow the
        # new passage rather than a memorised number in the model or graph.
        price = next(row for row in ROWS if row["source"] == "PRICE-1")
        original = price["en"]
        try:
            price["en"] = "Synthetic inspection fee is 321 rupees."
            doc = execute(self.store, build(self.store), self.store.seed(), 1, "1",
                          "AC broken, near Gate 2, 9 am, What is the visit fee?")
            self.assertEqual(doc["answer"]["answer"], price["en"])
            self.assertEqual(doc["decision"]["action"], "confirmed")
        finally:
            price["en"] = original

    def test_19_reschedule_requires_a_change(self):
        doc = execute(self.store, build(self.store), self.store.seed(), 1, "3",
                      "Washer leaking, near Library, 9 am")
        self.assertTrue(doc["decision"]["human"])
        self.assertIn("existing slot", doc["decision"]["reason"])
