import unittest
from briefing import produce

def entry(name,link,region='安徽',facts=None):
    return dict(title=name,url=link,kind='招标',date='2026-12-10',region=region,source='测试',facts=facts or {})

class Briefing(unittest.TestCase):
    def test_group(self):
        name='长三角未来科创中心建筑及装饰装修设计项目'
        items,d=produce([entry('【房建·设计】'+name,'a'),entry('关于'+name+'的澄清说明公告','b'),
                         entry('【房建·设计】 '+name,'c','安徽省'),entry(name,'d','上海')],'2026-12-13',{})
        self.assertEqual(len(items),3)
        self.assertEqual(items[0]['related'][0]['url'],'b')
        self.assertFalse(items[-1]['changed'])
        self.assertEqual(d['updates'],1)

    def test_track(self):
        first=entry('某大学','a',facts={'报名截止':'2026-12-12'})
        second=entry('某大学','a',facts={'报名截止':'2026-12-18'})
        items,d=produce([second,entry('新项目','b')],'2026-12-13',{'items':[first],'updated':'2026-12-12'})
        self.assertEqual(d['added'],1)
        self.assertEqual(items[0]['history'][0]['was'],'2026-12-12')
        self.assertEqual(items[0]['next'][0],'2026-12-18')
        self.assertIn('教育科研',items[0]['types'])
        self.assertEqual(d['highlights'][0]['url'],'a')
