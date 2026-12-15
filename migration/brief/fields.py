"""Only retain labelled factual fields, never the source document."""
import datetime as dt
import re
import json
from urllib.error import HTTPError
from bs4 import BeautifulSoup

def extract(page, international):
    text = ' '.join(BeautifulSoup(page.decode('utf8'), 'html.parser').stripped_strings)
    data = {}
    if international:
        for label, key in [('Registration','报名截止'),('Submission','交稿截止')]:
            m = re.search(label+r'\s*:\s*(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})', text[:1000], re.I)
            if m:
                try:
                    data[key] = dt.datetime.strptime(' '.join(m.groups()),'%d %B %Y').date().isoformat()
                except ValueError:
                    pass
        return data
    text = re.sub(r'\s+', '', text)
    for key, label in [('报名截止','报名截止时间'),('投标截止','投标文件递交的截止时间|投标截止时间')]:
        m = re.search('(?:'+label+r')(?:为|：|:)?(20\d{2})年(\d{1,2})月(\d{1,2})日(?:(\d{1,2})[时:：](\d{1,2})分?)?',text)
        if m:
            try:
                d = dt.datetime(*[int(x or 0) for x in m.groups()])
                data[key] = d.strftime('%Y-%m-%d %H:%M' if m[4] else '%Y-%m-%d')
            except ValueError:
                pass
    due=re.search(r'并于(20\d\d)年(\d\d?)月(\d\d?)日(\d\d?)[:：](\d\d)(?:（北京时间）)?前递交(?:（上传）)?投标文件',text)
    if due and '投标截止' not in data:
        try:
            data['投标截止']=dt.datetime(*map(int,due.groups())).strftime('%Y-%m-%d %H:%M')
        except ValueError:
            pass
    for label in ['预算金额','最高限价']:
        price=re.search(label+r'（元）[：:]([\d,]+(?:\.\d+)?)(?![\d万])',text)
        if price:
            data[label]=price[1]+'元'
    joint=re.search(r'本项目(?:（(是|否)）|(不)?)接受联合体投标',text)
    if joint:
        data['联合体']='不接受' if joint[1]=='否' or joint[2] else '接受'
    if '专门面向中小企业采购' in text and '不专门面向中小企业采购' not in text:
        data['采购对象']='中小企业专项'
    req=re.search(r'(?:特定资格要求|投标人资质要求)[：:](.{1,280}?)(?:。|；|投标人业绩)',text)
    if req:
        levels=re.findall(r'(?:工程设计)?(?:综合|建筑行业(?:（建筑工程）)?|建筑工程专业)[甲乙丙]级(?:及以上)?',req[1])
        if levels:
            data['资质关键词']='、'.join(dict.fromkeys(levels))
    scope = re.search(r'(?:建设规模|项目规模|工程规模)[：:](.{1,650}?)(?:2\.7|项目投资估算|招标范围|投标人资格|申请人的资格)',text)
    if scope:
        parts = re.findall(r'(?:总建筑面积|翻建面积|改造建筑面积|建筑面积|总用地面积|用地面积)(?:为|约为|约)?[\d,.]+万?(?:平方米|㎡|m²)',scope[1])
        if parts:
            data['规模'] = '、'.join(parts[:3])
    for label in ['设计费','设计服务费','设计费最高限价','合同估算价']:
        m = re.search(label+r'[：:](约?[\d,.]+万?元)',text.split('投标人资格')[0])
        if m:
            data[label] = m[1]
    return data

def enrich(items, get, db, results):
    db.execute("CREATE TABLE IF NOT EXISTS facts(link text PRIMARY KEY, info jsonb, checked timestamptz)")
    for source, prefix, cap in [('安徽合肥公共资源交易中心','https://ggzy.hefei.gov.cn/jyxx/',5),
                                 ('浙江工商大学采购中心','https://cgzx.zjgsu.edu.cn/',3),
                                 ('南京大学基本建设处','https://jjc.nju.edu.cn/',3),
                                 ('上海大学采购管理系统','https://bidding.shu.edu.cn/sy/xtgg_detail.jsp?',3),
                                 ('Competitions.archi','https://competitions.archi/competition/',12)]:
        pending = sorted((i for i in items if i['source']==source and i['url'].startswith(prefix)),
                         key=lambda i:i['date'],reverse=True)
        for i in pending:
            old = db.execute("SELECT info, checked>now()-interval '24 hours' FROM facts WHERE link=%s",(i['url'],)).fetchone()
            if old:
                i['facts'] = old[0]
            if (old and old[1]) or not cap or results.get(source)!='完成':
                continue
            cap -= 1
            try:
                info = extract(get(i['url']),source=='Competitions.archi')
            except HTTPError as exc:
                if exc.code not in (404,410):
                    raise
                print('原文已失效，暂时隐藏',exc.code,i['url'],flush=True)
                info = {'removed':True}
            db.execute("""INSERT INTO facts VALUES(%s,%s,now()) ON CONFLICT(link)
                          DO UPDATE SET info=excluded.info,checked=excluded.checked""",(i['url'],json.dumps(info)))
            i['facts'] = info
            results['项目字段'] += int(bool(info) and not info.get('removed'))
