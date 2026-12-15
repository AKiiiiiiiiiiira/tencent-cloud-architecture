import re
import unicodedata
from quality import status

DELTA = ('上海','江苏','浙江','安徽')
TYPES = {
    '教育科研':'中学|小学|学校|校园|大学|校区|研究院|实验室|幼儿园|school|university',
    '住宅社区':'居住|住宅|住房|房地产|公寓|宿舍|社区|house|housing|apartment',
    '城市更新与景观':'更新|改造|公园|城市设计|片区规划|景观|广场|乡村|park\\b|urban|landscape',
    '文化体育':'文化|剧院|博物馆|美术馆|体育|展亭|场馆|少年宫|pavilion|arena|gallery|museum',
    '产业办公':'工业|科创|产业园|园区|物流|基地|厂房|办公|商务|科技园|office|factory',
    '医疗养老':'医院|医疗|卫生|养老|康复|hospital|clinic',
    '商业酒店':'酒店|商场|商业|旅馆|hotel|retail|restaurant',
    '交通市政':'车站|机场|管网|排水|供水|交通|枢纽|水环境|station|airport',
}
NOTICE = re.compile(r'暂停|中止|终止|恢复|澄清|变更|更正|补遗|补疑|延期|延长|答疑|重发|重新招标|二次招标|extension|extended',re.I)

def norm(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).casefold()

def project(title):
    s = re.sub(r'^(?:【房建·设计】|关于)','',norm(title))
    s = re.sub(r'(?:的)?(?:澄清说明|变更|更正|暂停|延期|补遗|澄清|答疑|补疑|恢复|中止|终止)(?:公告|通知)?$','',s)
    return re.sub(r'(?:公开)?招标公告$','',s)

def produce(rows, day, previous, now=None):
    now=now or day+' 00:00'
    old = {r['url']:r for r in previous.get('items',[])}
    distinct = {}
    for r in sorted(rows,key=lambda x:str(x['date']),reverse=True):
        r['date'] = str(r['date'])
        r['region'] = re.sub(r'省$','',r['region'] or '未标明')
        key = (r['kind'],r['region'],norm(r['title']))
        if key in distinct:
            if r.get('facts') and not distinct[key].get('facts'):
                distinct[key]['facts'] = r['facts']
            continue
        distinct[key] = r
    items = list(distinct.values())
    groups = {}
    for r in items:
        title = r['title']
        r['types'] = [tag for tag,pat in TYPES.items() if re.search(pat,title+' '+(r.get('zh') or ''),re.I)] or ['其他']
        before = old.get(r['url'],{})
        history = before.get('history',[])[:]
        if before:
            a,b = before.get('facts',{}),r.get('facts',{})
            for k in ['标题',*sorted(a.keys() & b.keys())]:
                x,y = (before['title'],title) if k=='标题' else (a[k],b[k])
                if x!=y:
                    history.insert(0,dict(day=day,field=k,was=x,now=y))
        r['history'] = history[:12]
        seen = r.pop('seen',None)
        r['new'] = str(seen)==day if seen else not before and bool(old)
        m = NOTICE.search(title) if r['kind']!='前沿' else None
        r['notice'] = m[0] if m else ''
        r['changed'] = bool(m or history)
        r['related'] = []
        key = project(title)
        if len(key)>=10 and r['kind']!='前沿':
            groups.setdefault((r['region'],key),[]).append(r)
        r['state']=status(r,now)
        dates = [(v,k) for k,v in r.get('facts',{}).items() if k.endswith('截止') and v>=now[:len(v)]]
        r['next'] = min(dates) if dates else None
    for group in groups.values():
        if len(group)<2 or not any(i['notice'] for i in group):
            continue
        for r in group:
            r['related'] = [{k:i[k] for k in ('title','url','date','source')} for i in group if i is not r]
            r['changed'] = True
    opportunities = [i for i in items if i['kind']!='前沿' and i['state'] not in ('暂停或终止','已截止','报名已截止')]
    due = sorted((i for i in opportunities if i['next']),key=lambda i:i['next'])
    picks = sorted((i for i in opportunities if i['region'] in DELTA and not i['notice']),
                   key=lambda i:(i['new'],i['date']),reverse=True)
    updates = sorted((i for i in items if i['notice'] or i['history']),
                     key=lambda i:(i['history'][0]['day'] if i['history'] else i['date'],i['region'] in DELTA),reverse=True)
    highlights = []
    for label, group in [('公告动态',updates),('最近截止',due),('长三角项目',picks)]:
        for r in group:
            if not any(h['url']==r['url'] for h in highlights):
                highlights.append(dict(label=label,url=r['url']))
                break
    return items,dict(day=day,added=sum(r['new'] for r in items),
        local=sum(r['region'] in DELTA and r['kind']!='前沿' for r in items),
        updates=len(updates),highlights=highlights)
