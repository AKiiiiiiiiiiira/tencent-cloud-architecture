import unittest
from fields import extract
from quality import unwanted,feed_kind,status,polish

class Quality(unittest.TestCase):
    def test_relevance(self):
        for t in ['某住宅二次供水设施改造设计','工业园区排水提质工程设计','110千伏接入工程勘察设计','医院施工招标','大学实验设备采购']:
            self.assertTrue(unwanted(t))
        self.assertFalse(unwanted('学校设计采购施工总承包(EPC)'))
        self.assertFalse(unwanted('大学施工图设计招标公告'))

    def test_international(self):
        self.assertEqual(feed_kind('International Design Competition'),'竞赛')
        self.assertEqual(feed_kind('Winner announced for Design Competition'),'前沿')
        self.assertEqual(polish('test','▁木质口音'),'木质点缀')

    def test_progress(self):
        for title,facts,out in [('暂停公告',{},'暂停或终止'),('二次招标',{},'重新招标'),
            ('项目',{'投标截止':'2026-12-14 10:00'},'已截止'),
            ('项目',{'报名截止':'2026-12-13','交稿截止':'2026-12-30'},'报名已截止'),
            ('项目',{'报名截止':'2026-12-13','交稿截止':'2026-12-14 09:00'},'已截止'),
            ('项目',{'投标截止':'2026-12-21'},'7 天内截止'),
            ('项目',{},'待核实')]:
            self.assertEqual(status(dict(kind='招标',title=title,facts=facts),'2026-12-14 10:15'),out)

    def test_eligibility(self):
        facts=extract('并于2026年12月22日 09:00（北京时间）前递交（上传）投标文件。最高限价（元）：500000 采购需求 本项目（是）接受联合体投标。特定资格要求：工程设计综合甲级资质或建筑行业乙级及以上资质。'.encode(),False)
        self.assertEqual(facts['投标截止'],'2026-12-22 09:00')
        self.assertEqual(facts['联合体'],'接受')
        self.assertIn('建筑行业乙级',facts['资质关键词'])
        self.assertEqual(facts['最高限价'],'500000元')
        self.assertNotIn('设计费',facts)
