import unittest
from fields import extract

class FieldTests(unittest.TestCase):
    def test_ignore_investment_and_experience(self):
        self.assertEqual(extract('项目投资估算：3456万元 投标人资格 总建筑面积约4500平方米'.encode(),False),{})

    def test_price_labels(self):
        self.assertEqual(extract('设计费：33万元，合同估算价：38万元'.encode(),False),
                         {'设计费':'33万元','合同估算价':'38万元'})

    def test_dates(self):
        self.assertEqual(extract('报名截止时间：2026年12月23日'.encode(),False)['报名截止'],'2026-12-23')
        self.assertEqual(extract('报名截止时间：2026年02月29日'.encode(),False),{})
        self.assertEqual(extract('投标文件递交的截止时间为2027年01月05日 10时00分'.encode(),False)['投标截止'],'2027-01-05 10:00')

    def test_registration_and_submission(self):
        self.assertEqual(extract(b'Registration: 1st January 2027 Submission: 2nd February 2027',True),
                         {'报名截止':'2027-01-01','交稿截止':'2027-02-02'})
