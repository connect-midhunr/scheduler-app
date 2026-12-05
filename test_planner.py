import unittest
from planner import overlaps,add_screening
class PlannerTests(unittest.TestCase):
 def test_conflict(self):
  a=dict(id='a',film_id='fa',start='2025-12-12T09:00',end='2025-12-12T11:05');b=dict(id='b',film_id='fb',start='2025-12-12T11:00',end='2025-12-12T12:30');c=dict(id='c',film_id='fc',start='2025-12-12T12:30',end='2025-12-12T14:00');s={'schedule':['a'],'watchlist':{'fa':'High'}}
  self.assertEqual(add_screening(s,b,{'a':a,'b':b}),['a']);self.assertEqual(s['schedule'],['b']);self.assertIn('fa',s['watchlist']);self.assertFalse(overlaps(b,c))
 def test_midnight(self):
  self.assertTrue(overlaps({'start':'2025-12-12T23:00','end':'2025-12-13T01:00'},{'start':'2025-12-13T00:30','end':'2025-12-13T02:00'}))
if __name__=='__main__':unittest.main()
