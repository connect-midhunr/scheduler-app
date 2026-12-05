import unittest
from planner import overlaps,add_screening,festival_date,festival_day
class PlannerTests(unittest.TestCase):
 def test_conflict(self):
  a=dict(id='a',film_id='fa',start='2025-12-12T09:00',end='2025-12-12T11:05');b=dict(id='b',film_id='fb',start='2025-12-12T11:00',end='2025-12-12T12:30');c=dict(id='c',film_id='fc',start='2025-12-12T12:30',end='2025-12-12T14:00');s={'schedule':['a'],'watchlist':{'fa':'High'}}
  self.assertEqual(add_screening(s,b,{'a':a,'b':b}),['a']);self.assertEqual(s['schedule'],['b']);self.assertIn('fa',s['watchlist']);self.assertFalse(overlaps(b,c))
 def test_midnight(self):
  self.assertTrue(overlaps({'start':'2025-12-12T23:00','end':'2025-12-13T01:00'},{'start':'2025-12-13T00:30','end':'2025-12-13T02:00'}))
 def test_festival_boundary(self):
  self.assertEqual(festival_date('2025-12-15T00:00:00'),'2025-12-14')
  self.assertEqual(festival_day('2025-12-18T00:00:00'),6)
  self.assertEqual(festival_day('2025-12-18T12:15:00'),7)
  self.assertEqual(festival_date('2025-12-15T06:59:59'),'2025-12-14')
  self.assertEqual(festival_date('2025-12-15T07:00:00'),'2025-12-15')
if __name__=='__main__':unittest.main()
