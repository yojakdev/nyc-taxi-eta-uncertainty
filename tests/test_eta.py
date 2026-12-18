import json, sqlite3, threading, unittest
from urllib.request import urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
import numpy as np
import pandas as pd
from app import load,handler
from eta import PICKUP,DROPOFF,FEATURES,ROOT,clean_month,feature_frame,conformal_offset,intervals

class LogicTests(unittest.TestCase):
    def test_target_excluded_and_invalid_rows(self):
        raw=pd.DataFrame({PICKUP:pd.to_datetime(['2025-01-01 08:00','2025-01-01 09:00','2025-01-31 23:50']),
                          DROPOFF:pd.to_datetime(['2025-01-01 08:13','2025-01-01 08:55','2025-02-01 00:10']),
                          'PULocationID':[161]*3,'DOLocationID':[230]*3})
        cleaned=clean_month(raw,'2025-01')
        self.assertEqual(list(cleaned.duration_min),[13])
        self.assertEqual(list(feature_frame(cleaned).columns),FEATURES)
        self.assertNotIn(DROPOFF,feature_frame(cleaned))
        self.assertEqual(feature_frame(cleaned).hour.iloc[0],8)

    def test_finite_sample_rank(self):
        self.assertEqual(conformal_offset(np.arange(10),np.zeros(10),np.zeros(10),.8),8)
        with self.assertRaises(ValueError):
            conformal_offset(np.zeros(2),np.zeros(2),np.zeros(2),.95)

    def test_order_and_nonnegative(self):
        low,high=intervals(np.array([12,-4]),np.array([7,-3]),np.array([20,0]),2)
        self.assertEqual(low.tolist(),[5,0])
        self.assertEqual(high.tolist(),[20,0])

    def test_sql_aggregation_and_median_on_fixture(self):
        # Query semantics smoke-tested on SQLite with MySQL HOUR emulated.
        db=sqlite3.connect(':memory:')
        db.create_function('HOUR',1,lambda dt:int(dt[11:13]))
        db.create_function('FLOOR',1,lambda v:int(v//1))
        db.execute('CREATE TABLE clean_trips (trip_id INT, pickup_at TEXT, pickup_zone INT, dropoff_zone INT, duration_min REAL)')
        db.executemany('INSERT INTO clean_trips VALUES (?,?,?,?,?)',[
            (i,'2025-03-04 08:00',1,2,float(i)) for i in range(1,21)]+[
            (99,'2025-03-04 08:00',3,4,150.)])
        for q,expected in [('02_slowest_routes.sql',(1,2,8,20,10.5)),('03_route_medians.sql',(1,2,20,10.5))]:
            self.assertEqual(db.execute((ROOT/'sql'/q).read_text()).fetchall(),[expected])

class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle,cls.report,cls.zones=load()
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),handler(cls.bundle,cls.report,cls.zones))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
    def test_home_and_estimate(self):
        with urlopen(self.url+'/',timeout=8) as f:
            home=f.read().decode()
        self.assertIn('Try a route',home)
        self.assertIn('50,000',home)
        args='?pickup=161&dropoff=230&when=2025-03-12T17%3A30'
        with urlopen(self.url+'/estimate'+args,timeout=12) as f:
            result=f.read().decode()
        self.assertRegex(result,r'<strong>\d+–\d+ min</strong>')
        self.assertIn('Point estimate:',result)
    def test_rejects_invalid_zone(self):
        with self.assertRaises(HTTPError) as err:
            urlopen(self.url+'/estimate?pickup=999&dropoff=230&when=2025-03-12T17%3A30',timeout=8)
        self.assertEqual(err.exception.code,400)
        self.assertIn(b'Choose two listed zones',err.exception.read())
        err.exception.close()
    def test_metrics_bound(self):
        actual=self.report
        self.assertGreater(actual['coverage'],actual['uncalibrated_coverage'])
        self.assertLess(actual['model_mae'],actual['baseline_mae'])
        self.assertAlmostEqual(actual['coverage']+actual['above_range']+actual['below_range'],1)
        self.assertEqual(sum(i['trips'] for i in actual['by_time']),50000)

if __name__=='__main__':
    unittest.main()
