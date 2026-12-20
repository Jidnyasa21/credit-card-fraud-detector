import json
from http.server import ThreadingHTTPServer
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from app import make_handler
from model import SPLIT, ap, curve, decisions, evaluate, generate, select_threshold, splits


class FraudTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = evaluate()

    def test_seed_and_temporal_split(self):
        events = generate()
        self.assertEqual(events, generate())
        self.assertNotEqual(events, generate(11))
        train, valid, test = splits(events)
        self.assertEqual([len(g) for g in (train, valid, test)], [3360, 840, 1400])
        self.assertLess(train[-1].day, valid[0].day)
        self.assertLess(valid[-1].day, test[0].day)
        self.assertTrue(all(len(e.vector()) == 6 for e in events))

    def test_paired_scores(self):
        points = curve([.1, .9, .9], [0, 1, 0])
        self.assertEqual(len(points), 2)
        self.assertAlmostEqual(ap(points), .5)
        self.assertEqual(curve([.3, .4], [0,0]), [])

    def test_budget_and_edge_cases(self):
        s, y = [.7, .6, .5, .4], [1,0,1,0]
        self.assertEqual(select_threshold(s,y,.25),.7)
        self.assertEqual(select_threshold(s,y,0),1)
        self.assertEqual(decisions(s,y,1)["precision"],0)
        for cap, policy in zip((.03,.06,.1,.2),self.report["policies"]):
            self.assertLessEqual(policy["validation"]["alert_rate"],cap)
            self.assertEqual(sum(policy["test"][k] for k in ("tp","fp","fn","tn")),1400)

    def test_reproducible_report(self):
        m = self.report["metrics"]
        self.assertAlmostEqual(m["average_precision"], .1678515, places=6)
        self.assertAlmostEqual(m["amount_baseline"], .0666346, places=6)
        self.assertGreater(m["average_precision"],m["amount_baseline"])
        self.assertEqual(m["operating_point"]["alerts"],159)
        self.assertTrue(all(0<e["score"]<1 for e in self.report["events"]))

    def test_real_http_routes(self):
        with ThreadingHTTPServer(("127.0.0.1",0),make_handler(self.report)) as server:
            th = threading.Thread(target=server.serve_forever,daemon=True)
            th.start()
            base=f"http://127.0.0.1:{server.server_port}"
            try:
                with urlopen(base+"/",timeout=3) as r:
                    self.assertIn(b"Credit Card Fraud Detector",r.read())
                    self.assertIn("default-src 'self'",r.headers["Content-Security-Policy"])
                for path in ("/styles.css","/dashboard.js"):
                    with urlopen(base+path,timeout=3) as r:
                        self.assertEqual(r.status,200)
                with urlopen(base+"/api/report",timeout=3) as r:
                    self.assertEqual(json.load(r), self.report)
                with self.assertRaises(HTTPError) as err:
                    urlopen(base+"/model.py",timeout=3)
                self.assertEqual(err.exception.code,404)
            finally:
                server.shutdown()
                th.join()


if __name__ == "__main__":
    unittest.main()
