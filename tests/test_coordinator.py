import unittest, tempfile, json
from pathlib import Path
from orchestration.coordinator import Queue
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.p=Path(self.tmp.name)/'tasks.json'; self.p.write_text(json.dumps([dict(id='a',owner='ASTRA',deps=[],status='pending'),dict(id='b',owner='OPUS',deps=['a'],status='pending')])); self.q=Queue(self.p)
 def tearDown(self): self.tmp.cleanup()
 def test_ready(self): self.assertEqual(self.q.ready(),['a'])
 def test_wrong_owner(self):
  with self.assertRaises(ValueError): self.q.start('a','OPUS')
 def test_dependency(self):
  with self.assertRaises(ValueError): self.q.start('b','OPUS')
 def test_review(self):
  self.q.start('a','ASTRA'); self.q.submit('a','ASTRA','test log')
  with self.assertRaises(ValueError): self.q.review('a','ASTRA')
 def test_evidence(self):
  self.q.start('a','ASTRA')
  with self.assertRaises(ValueError): self.q.submit('a','ASTRA',' ')
 def test_persistence(self):
  self.q.start('a','ASTRA'); self.q.submit('a','ASTRA','test log'); self.q.review('a','OPUS'); self.assertEqual(Queue(self.p).ready(),['b'])
