import unittest
import pandas as pd
from pilot import evaluate,out

class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df=pd.concat([pd.read_csv(p,float_precision='round_trip').drop(columns=['post_only','paired']) for p in sorted(out.glob('*-scores.csv'))],ignore_index=True)
    def test_labels(self):
        self.assertEqual(len(self.df),1850)
        self.assertTrue(self.df.uid.is_unique)
        self.assertEqual(self.df.severe.sum(),24)
        self.assertTrue((self.df.severe==self.df.label.isin(['major-damage','destroyed'])).all())
    def test_leakage_guard(self):
        bad=self.df.copy()
        bad.loc[0,'uid']=bad.uid.iloc[-1]
        with self.assertRaises(AssertionError):
            evaluate(bad)
    def test_ranking(self):
        results=evaluate(self.df)
        self.assertEqual(results.budget.tolist(),[168]*4+[18]*4)
        self.assertEqual(results.hits.tolist(),[0,0,0,1,7,5,3,2])

if __name__=='__main__':
    unittest.main()
