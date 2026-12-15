import datetime as dt
import email.utils
import gzip
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse as url
import urllib.request as http
import urllib.robotparser
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg
from bs4 import BeautifulSoup
from retry_http import TimeoutRetries
from quality import LISTS, FEEDS, campus, feed_kind, polish, unwanted, landscape_calls

ROOT = Path('/var/lib/archbrief')
TZ = ZoneInfo('Asia/Shanghai')
NOW = dt.datetime.now(TZ)
TODAY = NOW.date()
UA = 'ArchitectureBrief/1.0'
GG = 'https://www.ggzy.gov.cn'
XA = 'https://www.xiongan.gov.cn/'
FEED = 'https://www.dezeen.com/architecture/feed/'
REGIONS = {'310000':'上海', '320000':'江苏', '330000':'浙江', '340000':'安徽'}
COMP = re.compile('设计竞赛|设计大赛|设计征集|方案征集|设计国际|创意大赛|国际征集')
BUILDING = re.compile('建筑|学校|中学|小学|大学|幼儿园|医院|中心|厂房|园区|办公|基地|住房|住宅|酒店|街区|城市更新|旧城|场馆|产业园|文旅|校园|宿舍|校区|用房|图书馆|博物馆|美术馆|体育馆|广场|公共空间|文化馆|社区|商业|风貌|科技园|景观|公园|片区')
cache = {}
last = {}
results = {}
db = psycopg.connect(host='briefdb',port=5432,dbname='archbrief',user='archbrief',
                     password=Path('/run/brief-password').read_text().strip(),autocommit=True)
if not db.execute('select pg_try_advisory_lock(12130700)').fetchone()[0]:
    raise SystemExit('已有采集任务运行中')
db.execute("""CREATE TABLE IF NOT EXISTS stories(
    link text PRIMARY KEY, title text, published date, category text,
    region text, source text, translation text, first_seen timestamptz DEFAULT now())""")
db.execute("""CREATE TABLE IF NOT EXISTS runs(
    stamp timestamptz, source text, result text, PRIMARY KEY(stamp,source))""")

@TimeoutRetries
def request(address, form=None):
    site = url.urlsplit(address).netloc
    time.sleep(max(0, last.get(site,0)+2-time.monotonic()))
    last[site] = time.monotonic()
    data = url.urlencode(form).encode() if form else None
    req = http.Request(address,data,headers={'User-Agent':UA})
    with http.urlopen(req,timeout=18) as resp:
        raw = resp.read(5000001)
        if len(raw)>5000000:
            raise ValueError('响应过大')
        return gzip.decompress(raw) if raw.startswith(b'\x1f\x8b') else raw

def get(address,form=None):
    site = url.urlsplit(address).netloc
    if site not in cache:
        parser = urllib.robotparser.RobotFileParser()
        try:
            rules = request('https://'+site+'/robots.txt').decode('utf8','replace')
        except urllib.error.HTTPError as ex:
            if ex.code != 404:
                raise
            rules = ''
        parser.parse(rules.splitlines())
        cache[site] = parser
    if not cache[site].can_fetch(UA,address):
        raise PermissionError('robots.txt 禁止访问')
    return request(address,form)

def add(source,category,title,link,date,region=''):
    if category=='招标' and unwanted(title):
        return
    title = ' '.join(BeautifulSoup(title,'html.parser').stripped_strings)
    if not title or not link.startswith(('https://','http://')) or date>TODAY:
        return
    db.execute("""INSERT INTO stories(link,title,published,category,region,source)
       VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(link) DO UPDATE SET
       title=excluded.title,published=excluded.published,region=excluded.region,
       category=excluded.category, translation=CASE WHEN stories.title=excluded.title
       THEN stories.translation END""",(link,title,date,category,region,source))
    results[source] += 1

def tenders(source):
    queries = [('设计',region,'03') for region in REGIONS]
    queries += [('设计','','02'),('建筑设计','','03'),('方案征集','','04'),('设计竞赛','','04'),('城市设计','','03'),('设计征集','','04')]
    for term,region,period in queries:
        form = dict(DEAL_CLASSIFY='01',DEAL_STAGE='0101',DEAL_TIME=period,FINDTXT=term,PAGENUMBER=1)
        if region:
            form['DEAL_PROVINCE']=region
        if term=='设计' and not region:
            form['DEAL_TRADE']='E47'
        obj=json.loads(get(GG+'/information/pubTradingInfo/getTradList',form))
        if obj.get('code')!=200:
            raise RuntimeError('平台暂停查询 '+str(obj.get('code')))
        for row in obj['data']['records']:
            title=row['title']
            category='竞赛' if COMP.search(title) else '招标'
            if category=='招标' and not BUILDING.search(title):
                continue
            if re.search('结果公告|中标候选|中标结果|终止公告|废标|流标|水利|公路|电网|输变电|农田',title):
                continue
            province=REGIONS.get(row['province'],row['provinceText'])
            add(source,category,title,url.urljoin(GG,row['url']),dt.date.fromisoformat(row['publishTime'][:10]),province)

LOCAL_LISTS = {
    '上海市政府·地区动态': ('上海', 'https://www.shanghai.gov.cn/nw15343/', r'/nw15343/'),
    '浙江省公共资源交易服务平台': ('浙江', 'https://ggzy.zj.gov.cn/', r'/jyxxgk/002001/002001001/'),
    '安徽合肥公共资源交易中心': ('安徽', 'https://ggzy.hefei.gov.cn/', r'/jyxx/(002001/002001001|002013/002013001)/'),
}
CALL = re.compile('设计竞赛|设计大赛|设计征集|方案.{0,5}征集|设计.{0,5}国际咨询|设计.{0,5}国际征集|国际.{0,6}设计咨询|概念设计比赛')
CLOSED = re.compile('中标|成交|终止|流标|废标|评审|结果|获奖|入围|公示|揭晓|深化阶段|投票|补疑|取消|回顾|颁奖|落幕|圆满|报名截止|服务商征集')
SCOPE = re.compile('建筑|城市设计|城市更新|规划设计|景观|空间设计|园林|公园|公共空间|街区|风貌|片区|展亭|乡村设计|乡村建筑')

def opportunity(title):
    if CLOSED.search(title) or re.search('设备|软件|管网|污水|管道|公路|输变电|水利|标识|标志|海报|文创|LOGO|采购需求|组织服务|赛事服务', title, re.I):
        return
    if CALL.search(title) and SCOPE.search(title):
        return '竞赛'
    if '设计' in title and (BUILDING.search(title) or SCOPE.search(title) or '科创港' in title or '少年宫' in title) and re.search('招标公告|磋商公告|采购公告|资审公告|资格预审公告', title):
        return '招标'

def local_list(source):
    region, page, prefix = LOCAL_LISTS[source]
    soup = BeautifulSoup(get(page).decode(), 'html.parser')
    found = set()
    for a in soup.select('a[href]'):
        href = a['href']
        m = re.fullmatch(prefix + r'(?P<day>\d{8})/[\w-]+\.html', href)
        if not m or href in found:
            continue
        found.add(href)
        title = (a.get('title') or a.get_text(strip=True)).strip()
        kind = opportunity(title)
        day = dt.datetime.strptime(m['day'], '%Y%m%d').date()
        if kind and day >= TODAY - dt.timedelta(days=30):
            add(source, kind, title, url.urljoin(page, href), day, region)
    if not found:
        raise ValueError('地方列表未找到公告链接')

def anhui(source):
    cz = source.startswith('滁州')
    page = 'https://ggzy.chuzhou.gov.cn/' if cz else 'https://ggzy.luan.gov.cn/'
    prefix, category, selector = (('/bussinessInfo/bussinessJSGC.html?', '005001002','.ewb-notice-time')
                                  if cz else ('/jyxxparentDetail.html?', '001001002','.ewb-col-date'))
    soup = BeautifulSoup(get(page).decode(),'html.parser')
    rows = {}
    found = False
    for a in soup.select('li a[href][title]'):
        href = a['href']
        if not href.startswith(prefix) or url.parse_qs(url.urlsplit(href).query).get('categorynum') != [category]:
            continue
        date = a.find_parent('li').select_one(selector)
        if not date:
            continue
        found = True
        title = a['title'].strip()
        if not cz and '公告中' not in a.get_text(strip=True):
            continue
        kind = opportunity(title+'招标公告')
        if cz and title.startswith('【房建·设计】') and not CLOSED.search(title):
            kind = kind or '招标'
        day = dt.date.fromisoformat(date.get_text(strip=True))
        if kind and TODAY-dt.timedelta(days=30) <= day <= TODAY and (title not in rows or rows[title][0]<day):
            rows[title] = (day,kind,url.urljoin(page,href))
    if not found:
        raise ValueError('未识别到工程公告日期')
    for title,(day,kind,link) in rows.items():
        add(source,kind,title,link,day,'安徽')

def procurement(source):
    queries = [('城市设计', r) for r in REGIONS]
    queries += [(t, '') for t in ('设计竞赛','设计国际咨询','设计方案征集','建筑设计')]
    for term, region in queries:
        form = dict(DEAL_CLASSIFY='02', DEAL_STAGE='0201', DEAL_TIME='04', FINDTXT=term, PAGENUMBER=1)
        if region:
            form['DEAL_PROVINCE'] = region
        obj = json.loads(get(GG+'/information/pubTradingInfo/getTradList', form))
        if obj.get('code') != 200:
            raise RuntimeError('采购公告查询暂停')
        records = obj['data']['records']
        closed = [r['title'] for r in records if CLOSED.search(r['title'])]
        seen = set()
        for r in records:
            title = r['title'].strip()
            kind = opportunity(title)
            day = dt.date.fromisoformat(r['publishTime'][:10])
            if not kind or r['informationType'] != '0201' or title in seen or day < TODAY - dt.timedelta(days=7):
                continue
            stem = re.split('竞争性磋商|公开招标|招标公告|采购公告',title)[0]
            if len(stem) >= 8 and any(stem in t for t in closed):
                continue
            if not r['url'].startswith('/information/deal/'):
                continue
            seen.add(title)
            add(source, kind, title, url.urljoin(GG,r['url']), day, REGIONS.get(r['province'], r['provinceText']))

def domestic(source):
    for page in ('tzgg.html',''):
        soup=BeautifulSoup(get(XA+page).decode(),'html.parser')
        links=soup.select('a[href*="/c.html"]')
        if not links:
            raise ValueError('公告列表结构发生变化')
        for a in links:
            title=a.get_text(strip=True)
            match=re.search(r'(\d{8})/',a['href'])
            if not match or not re.search('建筑|城市设计|设计大赛|设计竞赛|城市更新|绿色建造|智慧建造|智能建造|方案征集',title):
                continue
            category='竞赛' if COMP.search(title) and not re.search('投票|获奖|结果|评选',title) else '前沿'
            add(source,category,title,url.urljoin(XA,a['href']),dt.date.fromisoformat(match[1]),'河北')

def international(source):
    feed=FEEDS.get(source,FEED)
    items=ET.fromstring(get(feed)).findall('./channel/item')
    if not items:
        raise ValueError('RSS 无条目')
    for item in items[:20]:
        date=email.utils.parsedate_to_datetime(item.findtext('pubDate')).astimezone(TZ).date()
        title=html.unescape(item.findtext('title') or '').strip()
        link=item.findtext('link') or ''
        if source in FEEDS and (not link.startswith('https://'+url.urlsplit(feed).netloc+'/') or date<TODAY-dt.timedelta(days=29)):
            continue
        add(source,feed_kind(title) if source in FEEDS else '前沿',title,link,date,'国际')

SZ = 'https://www.szdesigncenter.com/design_competitions/home'
ARCHI = 'https://competitions.archi/feed/'
UIA = 'https://www.uia-architectes.org/en/feed/'
BUSTLER = 'https://bustler.net/feed/competitions'

def shenzhen(source):
    cards = BeautifulSoup(get(SZ).decode(), 'html.parser').select('.tab-card')
    if not any(c.select_one('.table-name a[href]') for c in cards):
        raise ValueError('竞赛列表结构发生变化')
    for card in cards:
        a = card.select_one('.table-name a[href]')
        if not a or not re.fullmatch(r'/design_competitions/\d+(?:\?.*)?', a['href']):
            continue
        text = card.get_text(' ', strip=True)
        date = re.search(r'\b(\d{4}\.\d{2}\.\d{2})\b', text)
        if not date or '报名中' not in text or re.search('报名结束|报名截止|评审结果|定标结果|预审结果', text):
            continue
        title = a.get_text(strip=True)
        if not re.search('建筑设计|规划设计|景观设计|城市设计|建筑方案', text):
            continue
        kind = '招标' if '招标' in title and not COMP.search(title) else '竞赛'
        add(source, kind, title, url.urljoin(SZ, a['href'].split('?')[0]),
            dt.datetime.strptime(date[1], '%Y.%m.%d').date(), '广东')

def competition_feed(source, feed):
    entries = ET.fromstring(get(feed)).findall('./channel/item')
    if not entries:
        raise ValueError('竞赛 RSS 无条目')
    for entry in entries[:30]:
        title = html.unescape(entry.findtext('title') or '').strip()
        link = (entry.findtext('link') or '').strip()
        tags = {c.text for c in entry.findall('category')}
        if not link.startswith('https://' + url.urlsplit(feed).netloc + '/'):
            continue
        if re.search(r'\b(results?|winners?|awards?|prizes?|jury|shortlist\w*|announces? winners|closed|masterclass|workshop|writing|essay|photography|furniture|lamp|gift)\b', title, re.I):
            continue
        if feed == ARCHI:
            if not {'Architecture','All competitions'} <= tags or tags & {'Results','Awards'} or '/competition/' not in link:
                continue
        elif feed == BUSTLER:
            if '/competitions/' not in link or re.search(r'\b(residency|fellowship|scholarship|lecture|book|course|film|poster|logo)\b',title,re.I):
                continue
            key = re.sub(r' competition$', '', title.lower())
            if db.execute("""SELECT 1 FROM stories WHERE category='竞赛' AND source='Competitions.archi'
                     AND published >= current_date-30 AND lower(title) IN (%s,%s) LIMIT 1""",
                     (key,key+' competition')).fetchone():
                continue
        elif not re.search(r'\bcompetitions?\b', title, re.I) or not re.search(
                r'open call|launch|registration|call for|invites?|opens?|deadline', title, re.I):
            continue
        stamp = entry.findtext('pubDate')
        if feed == BUSTLER and re.fullmatch(r'[A-Za-z]+ \d{1,2}, \d{4}',stamp or ''):
            date = dt.datetime.strptime(stamp,'%b %d, %Y').date()
        else:
            date = email.utils.parsedate_to_datetime(stamp).astimezone(TZ).date()
        if TODAY - dt.timedelta(days=30) <= date <= TODAY:
            add(source, '竞赛', title, link, date, '国际')

COMPETITION_ZH = {
    'LAGI 2027 Salt Lake City': 'LAGI 2027 盐湖城市民中心广场可再生能源公共艺术设计竞赛',
    'Urban River Reclamation Park': '城市河流复兴公园设计竞赛',
    'OPEN CALL: Design a VIP lounge for the world’s largest hockey arena': '公开征集｜全球最大冰球馆贵宾休息室设计',
    'OPEN CALL: Designing a resilient rural future for Ukraine': '公开征集｜乌克兰韧性乡村的未来设计',
    'The Bath in the Lake Competition': '湖中浴场设计竞赛',
    'Function Follows Form': '功能追随形式',
    'Desert Oasis Pavilion (AlUla, Saudi Arabia)': '沙漠绿洲展亭（沙特阿拉伯埃尔奥拉）',
    'Dark Sky Pavilion. International Architecture Competition': '暗夜展亭国际建筑设计竞赛',
    'CPDI Africa 2026 Global Design Competition': 'CPDI 非洲 2026 全球设计竞赛',
    'The Italy Olive Pavilion competition': '意大利橄榄主题展亭设计竞赛',
    'Amazon River Dwellers': '亚马孙河居民',
    'Dzepane Fortress Competition': 'Dzepane 堡垒设计竞赛',
    'BRUGNERA FUTURA Competition': '布鲁涅拉的未来（BRUGNERA FUTURA）设计竞赛',
}

def translate(source):
    rows=db.execute("SELECT link,title FROM stories WHERE region='国际' AND translation IS NULL ORDER BY published DESC LIMIT 30").fetchall()
    if not rows:
        return
    import ctranslate2
    import sentencepiece
    folder='/opt/archbrief/translate-en_zh-1_9/'
    sp=sentencepiece.SentencePieceProcessor(model_file=folder+'sentencepiece.model')
    engine=ctranslate2.Translator(folder+'model',compute_type='int8',intra_threads=1)
    for link,title in rows:
        english=re.sub(r'^open call[:：]?\s*', '', title, flags=re.I)
        tokens=sp.encode(english,out_type=str)
        zh=sp.decode(engine.translate_batch([tokens],beam_size=3,max_decoding_length=120)[0].hypotheses[0]).replace('▁',' ').strip()
        if english != title:
            zh='公开征集｜'+zh
        if zh:
            db.execute('UPDATE stories SET translation=%s WHERE link=%s',(zh,link))
            results[source]+=1

def save(path,data):
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,default=str),encoding='utf8')
    temp.chmod(0o644)
    temp.replace(path)

sources = [('全国公共资源交易平台',tenders),('全国公共资源交易平台·政府采购',procurement),
           *((name,local_list) for name in LOCAL_LISTS),
           ('滁州市公共资源交易中心',anhui),('六安市公共资源交易中心',anhui),
           ('中国雄安官网',domestic),('Dezeen',international),
           *((name,lambda s:campus(s,get,add,TODAY)) for name in LISTS),
           *((name,international) for name in FEEDS),
           ('WLA 国际景观竞赛',lambda s:landscape_calls(s,get,add,TODAY)),
           ('深圳市城市设计促进中心',shenzhen),
           ('Competitions.archi',lambda s: competition_feed(s, ARCHI)),
           ('Bustler',lambda s: competition_feed(s, BUSTLER)),
           ('国际建筑师协会 UIA',lambda s: competition_feed(s, UIA))]
for source,task in sources + [('英译中',translate)]:
    results[source]=0
    try:
        task(source)
        status='完成'
    except Exception as exc:
        status=f'{type(exc).__name__} {str(exc)[:120]}'
    print(source,results[source],status,flush=True)
    db.execute('INSERT INTO runs VALUES (%s,%s,%s)',(NOW,source,f'{status} · {results[source]}'))
    results[source]=status
rows=db.execute("""SELECT category,title,link,published,region,source,translation,
    (first_seen AT TIME ZONE 'Asia/Shanghai')::date
    FROM stories WHERE published >= %s AND title !~ '结果公告|中标候选|中标结果' ORDER BY published DESC,link""",(TODAY-dt.timedelta(days=29),)).fetchall()
items=[dict(zip(('kind','title','url','date','region','source','zh','seen'),r)) for r in rows]
items=[r for r in items if r['kind']!='招标' or not unwanted(r['title'])]
for item in items:
    if item['zh']:
        item['zh']=polish(item['title'],item['zh'])
    if item['source'] in ('Competitions.archi','Bustler') and item['title'] in COMPETITION_ZH:
        item['zh']=COMPETITION_ZH[item['title']]
from fields import enrich
results['项目字段']=0
try:
    enrich(items,get,db,results)
    status='完成'
except Exception as exc:
    status=f'{type(exc).__name__} {str(exc)[:120]}'
print('项目字段',results['项目字段'],status,flush=True)
db.execute('INSERT INTO runs VALUES (%s,%s,%s)',(NOW,'项目字段',f"{status} · {results['项目字段']}"))
results['项目字段']=status
items=[i for i in items if not i.get('facts',{}).get('removed')]
if items:
    from briefing import produce
    path=ROOT/'public/news.json'
    items,digest=produce(items,TODAY.isoformat(),json.loads(path.read_text()) if path.exists() else {},NOW.strftime('%Y-%m-%d %H:%M'))
    save(path,dict(updated=NOW.strftime('%Y-%m-%d %H:%M'),items=items,digest=digest,
         failed=[s for s,v in results.items() if v!='完成']))
save(ROOT/'private/status.json',db.execute("SELECT stamp AT TIME ZONE 'Asia/Shanghai',source,result FROM runs ORDER BY stamp DESC LIMIT 80").fetchall())
metrics=[]
for name,total,ok,last_ok in db.execute("""SELECT source,count(*),count(*) FILTER(WHERE result LIKE '完成%'),
        max(stamp AT TIME ZONE 'Asia/Shanghai') FILTER(WHERE result LIKE '完成%')
        FROM runs WHERE stamp>=now()-interval '7 days' GROUP BY source ORDER BY source""").fetchall():
    if name in dict(sources):
        visible=[r for r in items if r['source']==name]
        metrics.append([name,results[name],f'{ok}/{total}',str(last_ok)[:16] if last_ok else '无',
                        len(visible),sum(r['new'] for r in visible),sum(bool(r.get('facts')) for r in visible)])
save(ROOT/'private/quality.json',metrics)
if not items or any(v!='完成' for v in results.values()):
    raise SystemExit(1)

