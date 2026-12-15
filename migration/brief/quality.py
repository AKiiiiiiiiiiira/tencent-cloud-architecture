"""Metadata-only feeds and deterministic quality rules for the briefing."""
import datetime as dt
import re
from urllib.parse import urljoin, urlsplit
from bs4 import BeautifulSoup

LISTS = {
    '上海大学采购管理系统': ('上海','https://bidding.shu.edu.cn/sy/xtgg_index.jsp','li a[href^="xtgg_detail.jsp?"][title]'),
    '南京大学基本建设处': ('江苏','https://jjc.nju.edu.cn/cgxx/list1.htm','li.news .news_title a[href$="page.htm"]'),
    '浙江工商大学采购中心': ('浙江','https://cgzx.zjgsu.edu.cn/4737/list.htm','a[title][href$="page.htm"]'),
    '建筑类大学国际联盟': ('国际','https://brauic.bucea.edu.cn/tzgg/index.htm','li a[href]'),
}
FEEDS = {'Architecture Today':'https://architecturetoday.co.uk/feed/',
         'World Landscape Architecture':'https://worldlandscapearchitect.com/feed/'}

def unwanted(title):
    if re.search('设备采购|设备购置|软件采购|管线迁改|供水设施|排水提质|污水管网|电力接入|千伏接入|管道施工|设计制作|平面设计|标识设计|广告设计|设计软件',title):
        return True
    return bool(re.search('施工招标|施工标段|施工总承包|施工采购|工程监理|施工监理|施工单位|路面维修',title)
                and not re.search('设计|EPC|方案征集',title,re.I))

def campus(source, get, add, today):
    region,page,selector=LISTS[source]
    soup=BeautifulSoup(get(page).decode('utf8'),'html.parser')
    count=0
    for a in soup.select(selector):
        href=urljoin(page,a['href'])
        host=urlsplit(href)
        if host.netloc!=urlsplit(page).netloc or host.scheme!='https' or 'token=' in href.lower():
            continue
        title=' '.join((a.get('title') or a.get_text(strip=True)).split())
        if region=='浙江':
            match=re.fullmatch(r'/(\d{4})/(\d{4})/c4737a\d+/page.htm',host.path)
            if not match:
                continue
            date=''.join(match.groups())
        else:
            if region=='国际' and not re.fullmatch('/tzgg/[a-f0-9]{32}.htm',host.path):
                continue
            date=re.search(r'20\d\d[-/]\d\d[-/]\d\d',a.find_parent('li').get_text(' ',strip=True))
            if not date:
                continue
            date=date[0].replace('/','-')
        count+=1
        day=dt.date.fromisoformat(date)
        if not 0 <= (today-day).days < 30 or re.search('公示|成交|中标|结果|获奖|入围|名单|废标|终止|决赛',title):
            continue
        if re.search('设计竞赛|设计大赛|设计方案征集|城市设计国际咨询|建筑竞赛',title):
            kind='竞赛'
        elif region!='国际' and '设计' in title and re.search('工程|建筑|修缮|校园|校区|景观|规划|装修|改造|设计服务',title):
            kind='招标'
        else:
            continue
        if not unwanted(title):
            add(source,kind,title,href,day,region if region!='国际' else '国内外')
    if not count:
        raise ValueError('公开列表缺少有效日期或链接')

def landscape_calls(source,get,add,today):
    page='https://worldlandscapearchitect.com/resources/competition/'
    cards=BeautifulSoup(get(page),'html.parser').select('article')
    count=0
    for card in cards:
        a=card.select_one('a[title][href]')
        match=re.search(r'[A-Z][a-z]+ \d{1,2}, 20\d\d',card.get_text(' ',strip=True))
        if not a or not match or not a['href'].startswith('https://worldlandscapearchitect.com/'):
            continue
        date=dt.datetime.strptime(match[0],'%B %d, %Y').date()
        count+=1
        if 0<=(today-date).days<30 and feed_kind(a['title'])=='竞赛':
            add(source,'竞赛',a['title'],a['href'],date,'国际')
    if not count:
        raise ValueError('竞赛列表没有可识别的发布日期')

def feed_kind(title):
    if re.search(r'\b(competition|design contest|call for designs)\b',title,re.I) and not re.search(
            r'\b(wins?|winners?|results?|shortlist\w*|jury|closed|awards?)\b',title,re.I):
        return '竞赛'
    return '前沿'

def status(row,now):
    if row['kind']=='前沿':
        return ''
    title=row['title']
    if re.search('暂停|中止|终止',title) and not re.search('恢复|重启',title):
        return '暂停或终止'
    if re.search('重新招标|二次招标|重发公告|再次招标|重新启动',title):
        return '重新招标'
    if re.search('延期|延长|日程变更',title):
        return '时间变更'
    dates=sorted((v,k) for k,v in row.get('facts',{}).items() if k.endswith('截止'))
    if not dates:
        return '待核实'
    if all(date < now[:len(date)] for date,_ in dates):
        return '已截止'
    for date,label in dates:
        if date >= now[:len(date)]:
            if (dt.date.fromisoformat(date[:10])-dt.date.fromisoformat(now[:10])).days<=7:
                return '7 天内截止'
            return '有后续截止日期'
        if label=='报名截止':
            return '报名已截止'
    return '已截止'

EDITED={
    'Xi’an Imperial Mansion | JTL Landscape Design': '西安 Imperial Mansion 项目｜JTL 景观设计',
    'Learning Through Landscape: Experiential Fieldwork in Landscape Architecture Education': '从景观中学习｜景观建筑教育中的体验式田野教学',
    'ASLA+IFLA | Call for Presentations': '美国景观设计师协会与国际风景园林师联合会征集演讲提案',
    'Timewalk Myeong-dong Shared Garden | Lab D+H Seoul\xa0 (랩디에이치 조경설계사무소)': '明洞 Timewalk 共享花园｜Lab D+H 首尔工作室',
    'Who will shape architecture and design over the next 20 years?': '未来二十年，谁将影响建筑与设计？',
    'Foomann Architects carries out Victorian cottage revamp like a "good car restoration"': 'Foomann Architects 以修复经典车的方式改造维多利亚时期住宅',
    'Who is Maya Bird-Murphy? Meet the architect Jeanne Gang says will shape the next 20 years': '认识 Maya Bird-Murphy｜珍妮·冈看好的未来建筑师',
    'Megafactory': '超级工厂',
    'Beyond the Fence: Pattern, Place and Shadow': '围栏之外｜图案、场所与光影',
    'Cityförster, Felixx and Aqua & Terra have started work on Kingston Harbour Walk': 'Cityförster、Felixx 与 Aqua & Terra 启动金斯顿港滨水步道项目',
    'Scottish Government form group to "ensure a sustainable and flourishing future" for Mackintosh Building': '苏格兰政府成立工作组，推动麦金托什大楼的可持续发展',
    'PUP Architects designs Devon cabin to feel like "a well-made coat"': 'PUP Architects 设计德文郡小屋，追求如精制外套般的包裹感',
    'Studio Bark designs moveable timber homes that retreat with the coast': 'Studio Bark 设计可移动木住宅，适应海岸线后退',
    'Who is Sol Camacho? Meet the architect Humberto Campana says will shape the next 20 years': '认识 Sol Camacho｜温贝托·坎帕纳看好的未来建筑师',
    'Bathing in island heritage': '沐浴海岛文化遗产',
    'New Architecture Writers – Open Call': 'New Architecture Writers 建筑写作计划公开招募',
    'Genesis Design California | Elysian Landscapes': 'Genesis 加州设计中心｜Elysian Landscapes 景观事务所',
    'Kingdom Tower in Riyadh damaged by Houthi strike': '利雅得王国塔在胡塞武装袭击中受损',
    'Muir Architecture designs Melbourne home to be "viewed through the adjacent landscape"': 'Muir Architecture 在墨尔本设计一座透过周边景观看见的住宅',
    '8 Bishopsgate': '伦敦主教门街 8 号（8 Bishopsgate）',
    'Still Standing: The Crown Zellerbach building, San Francisco, 1952': '屹立至今｜旧金山 Crown Zellerbach 大楼，1952 年',
    'The Ritz-Carlton, Bangkok: A Serene Urban Retreat of Timelessness': '曼谷丽思卡尔顿酒店｜历久弥新的静谧都市居所',
    'Shigeo Takizawa Architects designs minimalist Japanese home to have a "sense of depth and expansiveness"': 'Shigeo Takizawa Architects 以极简设计打造具有纵深与开阔感的日本住宅',
    'Ask the expert: Site practice for brickwork': '专家答疑｜砖砌体现场施工实务',
    'Villa Yakro Boutique Hotel | Yamoussoukro, Côte d’Ivoire | Urbanforms Studio': '科特迪瓦亚穆苏克罗 Villa Yakro 精品酒店｜Urbanforms Studio',
    'The Enslaved Burial Ground & Ancestral Memorial at Newton Plantation, Barbados': '巴巴多斯牛顿种植园被奴役者墓地与先祖纪念设施',
    'Grey-green walls and wood accents add warmth to concrete hotel in Mexico by Espacio 18 Arquitectura':'Espacio 18 Arquitectura 以灰绿墙面与木质点缀，为墨西哥混凝土酒店增添暖意',
    'Former White House ballroom architect unseats Kengo Kuma on War on Terrorism memorial design':'前白宫宴会厅建筑师取代隈研吾，接手反恐战争纪念设施设计',
    "This week Frank Gehry's Guggenheim Abu Dhabi\xa0opened to the public":'本周回顾｜弗兰克·盖里设计的阿布扎比古根海姆博物馆向公众开放',
    'Neolithic longhouses inform CobBauge community hub by Studio Dera':'Studio Dera 从新石器时代长屋汲取灵感，设计 CobBauge 社区中心',
    'Tod Williams and Billie Tsien win AIA Gold Medal for "enduring civic impact"':'托德·威廉姆斯与比莉·钱因凭借持续的公共影响力获美国建筑师协会金奖',
    "Frank Gehry's Guggenheim Abu Dhabi opens to the public":'弗兰克·盖里设计的阿布扎比古根海姆博物馆向公众开放',
    'RIBA president calls out London architecture festival for all-male panel':'英国皇家建筑师学会主席批评伦敦建筑节讨论嘉宾全为男性',
    'Dialog wraps Vancouver building in mass-timber exoskeleton':'DIALOG 为温哥华建筑增设重型木结构外骨架',
    'Foster + Partners reveals pyramidal skyscraper for JPMorgan in Canary Wharf':'福斯特建筑事务所公布金丝雀码头摩根大通金字塔形摩天楼方案',
    'Curving glass walls wrap minimalist cafe on Chinese lake by LZA':'LZA 以弧形玻璃幕墙围合湖畔极简咖啡馆',
    'Materials library: Office S&M':'材料库｜Office S&M 建筑事务所',
    'Building certified timber in from the start':'从设计初期引入认证木材',
    'Shenzhen Natural History Museum: landscape as architecture':'深圳自然博物馆｜景观作为建筑',
    'Designing for the 60%: why acoustics is an accessibility issue':'为 60% 的人设计｜建筑声学为何也是无障碍议题',
}
def polish(title,zh):
    if title in EDITED:
        return EDITED[title]
    for en,cn in [('Kengo Kuma','隈研吾'),('Frank Gehry','弗兰克·盖里'),('Foster + Partners','福斯特建筑事务所'),
                  ('地貌建筑','景观建筑'),('地貌设计','景观设计'),('建筑师工作室','建筑设计工作室'),('打开调用','公开征集'),('木质口音','木质点缀'),('建筑师公司','建筑事务所'),('建筑师事务所公司','建筑事务所'),
                  ('大规模木材','大体量工程木'),('幕布墙','幕墙'),('▁',' ')]:
        zh=zh.replace(en,cn)
    return zh.strip()
