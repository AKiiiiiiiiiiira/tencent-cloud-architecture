# -*- coding: utf-8 -*-
"""根据 图版索引.json 重新生成 参考图库.html（离线可用，数据内嵌）。
用法：python _tools/build_library.py      （在图库根目录或任意目录运行均可）
同时校验：路径是否存在、id 是否重复、分类是否合法、文件夹里是否有未登记图片。
"""
import json, os, sys, html
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = json.load(open(os.path.join(ROOT, '图版索引.json'), encoding='utf-8'))
items, CATS = D['items'], D['categories']

# ---------- 校验 ----------
errs, ids = [], set()
for e in items:
    if e['id'] in ids: errs.append(f"重复 id: {e['id']}")
    ids.add(e['id'])
    if e['cat'] not in CATS and e['cat'] != 'ARCHIVE': errs.append(f"{e['id']} 分类非法: {e['cat']}")
    if not os.path.exists(os.path.join(ROOT, e['path'])): errs.append(f"{e['id']} 文件不存在: {e['path']}")
    for k in ('office', 'project', 'method', 'note', 'grade'):  # 本地资料 source 为 file:/// 路径
        if not e.get(k): errs.append(f"{e['id']} 缺少字段 {k}")
listed = {os.path.normcase(os.path.normpath(e['path'])) for e in items}
for d, _, fs in os.walk(os.path.join(ROOT, '图版')):
    for f in fs:
        rel = os.path.normcase(os.path.normpath(os.path.relpath(os.path.join(d, f), ROOT)))
        if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')) and rel not in listed:
            errs.append(f"未登记图片: {rel}")
if errs:
    print('校验问题：'); [print('  -', x) for x in errs]
else:
    print('校验通过')

act = [e for e in items if e['status'] == 'active']
print(f"有效 {len(act)} 张 / 归档 {len(items) - len(act)} 张")
for c, n in CATS.items():
    print(f"  {c} {n}: {sum(e['cat'] == c for e in act)}")

slim = [{k: e.get(k, '') for k in ('id', 'office', 'project', 'typ', 'theme', 'method', 'family', 'note', 'cat',
                                   'grade', 'path', 'source', 'status', 'archive_reason', 'added_by', 'collection')} for e in items]
data = json.dumps(slim, ensure_ascii=False).replace('</', '<\\/')
cats = json.dumps(CATS, ensure_ascii=False)

PAGE = r'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>建筑分析图参考库</title><style>
:root{--bg:#f4f3ef;--ink:#1d2120;--mute:#6b706c;--line:#d6d4cc;--card:#fff;--acc:#c2401c;--chip:#e8e6df}
@media (prefers-color-scheme:dark){:root{--bg:#161818;--ink:#e9e8e3;--mute:#9a9e99;--line:#333735;--card:#1f2221;--acc:#ff7a50;--chip:#2a2d2c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 "Microsoft YaHei","PingFang SC",system-ui,sans-serif}
main{max-width:1720px;margin:auto;padding:32px 16px 60px}
header{border-top:5px solid var(--ink);padding:18px 0 6px;display:flex;flex-wrap:wrap;gap:10px 30px;align-items:end}
h1{font-size:clamp(26px,4vw,52px);letter-spacing:-.04em;margin:0;line-height:1}
#summary{color:var(--mute);margin:0}
nav#tabs{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0 10px}
nav#tabs button{border:1px solid var(--line);background:var(--card);color:var(--ink);padding:7px 12px;border-radius:2px;cursor:pointer;font:inherit}
nav#tabs button b{font-weight:400;color:var(--mute);margin-left:4px}
nav#tabs button[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}nav#tabs button[aria-pressed=true] b{color:inherit;opacity:.7}
form{display:flex;flex-wrap:wrap;gap:8px;padding:10px 0 14px;border-bottom:1px solid var(--line)}
input,select{font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);padding:7px 9px;min-width:0}
input[type=search]{flex:1 1 240px}label.ck{display:flex;align-items:center;gap:5px;color:var(--mute)}
#count{margin:12px 0;color:var(--mute)}
.pagebar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin:12px 0;color:var(--mute)}
.pagebar[hidden]{display:none}
.pagebar button{font:inherit;border:1px solid var(--line);background:var(--card);color:var(--ink);padding:7px 14px;cursor:pointer}
.pagebar button:disabled{opacity:.45;cursor:default}
.pagebar button:not(:disabled):hover,.pagebar button:focus-visible{border-color:var(--acc)}
section h2{font-size:20px;margin:26px 0 10px;display:flex;gap:10px;align-items:baseline}section h2 small{color:var(--mute);font-weight:400;font-size:13px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(270px,100%),1fr));gap:18px 14px}
.card{all:unset;cursor:pointer;display:block;background:var(--card);border:1px solid var(--line)}
.card:hover,.card:focus-visible{border-color:var(--acc)}
.card .im{height:200px;background:#fff;display:flex;align-items:center;justify-content:center;overflow:hidden}
.card img{max-width:100%;max-height:100%;object-fit:contain;display:block}
.card .tx{padding:8px 10px 10px}.card b{display:block;font-size:15px}.card small{display:block;color:var(--mute);font-size:12px}
.tag{display:inline-block;font-size:11px;padding:1px 6px;margin:4px 4px 0 0;background:var(--chip);border-radius:2px}
.tag.A{background:var(--acc);color:#fff}.arch{opacity:.55}
dialog{width:min(1320px,96vw);max-height:96vh;padding:14px;border:0;background:var(--card);color:var(--ink)}
dialog::backdrop{background:#0d0f0ecc}dialog .bar{display:flex;gap:8px;align-items:center;margin-bottom:8px}dialog .bar b{margin-right:auto}
dialog button{font:inherit;border:1px solid var(--line);background:var(--bg);color:var(--ink);padding:6px 12px;cursor:pointer}
dialog .full{background:#fff;display:flex;justify-content:center}dialog .full img{max-width:100%;height:min(66vh,860px);object-fit:contain}
#dt{margin:10px 0 2px;font-size:20px}#dm{color:var(--mute)}#dn{margin:8px 0}a{color:var(--acc);margin-right:16px}
footer{margin-top:40px;color:var(--mute);font-size:12px;border-top:1px solid var(--line);padding-top:12px}
</style></head><body><main>
<header><h1>建筑分析图参考库</h1><p id="summary"></p></header>
<nav id="tabs" aria-label="分类"></nav>
<form id="f" onsubmit="return false"><input type="search" id="q" placeholder="搜索 事务所 / 项目 / 方法 / 读图要点" aria-label="搜索">
<select id="fam" aria-label="视觉风格"><option value="">全部视觉风格</option></select>
<select id="grade" aria-label="等级"><option value="">全部等级</option><option value="A">A 标杆</option><option value="B">B 参考</option></select>
<select id="coll" aria-label="资料来源"><option value="">全部来源</option></select>
<label class="ck"><input type="checkbox" id="showArch">显示归档</label></form>
<div id="count" aria-live="polite" tabindex="-1"></div>
<nav id="pagesTop" class="pagebar" aria-label="图库上方翻页"></nav>
<div id="out"></div>
<nav id="pagesBottom" class="pagebar" aria-label="图库下方翻页"></nav>
<footer>仅供学习参考。图片版权归原事务所/摄影师所有，分类、等级与读图要点由本库整理；维护规则见《图库维护说明_Claude与Codex共享.md》。</footer></main>
<dialog id="v"><div class="bar"><b id="vi"></b><button id="pv">← 上一张</button><button id="nx">下一张 →</button><button id="cl">关闭</button></div>
<div class="full"><img id="im" alt=""></div><h2 id="dt"></h2><div id="dm"></div><p id="dn"></p><a id="lo" target="_blank">打开本地图像</a><a id="so" target="_blank" rel="noopener">原始出处 ↗</a></dialog>
<script>
const DATA=__DATA__,CATS=__CATS__,PAGE_SIZE=10;
let cur='ALL',list=[],idx=0,page=0;
const $=id=>document.getElementById(id);
[...new Set(DATA.map(d=>d.family).filter(Boolean))].sort().forEach(f=>$('fam').add(new Option(f,f)));DATA.forEach(d=>{if(!d.collection)d.collection='网络公开案例（ArchDaily 等）'});[...new Set(DATA.map(d=>d.collection))].sort().forEach(f=>$('coll').add(new Option(f,f)));
const act=DATA.filter(d=>d.status==='active');
$('summary').textContent=`${act.length} 张分析图 · ${Object.keys(CATS).length} 类 · ${new Set(act.map(d=>d.office)).size} 家事务所/团队 · A 级标杆 ${act.filter(d=>d.grade==='A').length} 张`;
function tabs(){const t=$('tabs');t.innerHTML='';const mk=(k,l,n)=>{const b=document.createElement('button');b.type='button';b.innerHTML=`${l}<b>${n}</b>`;b.setAttribute('aria-pressed',cur===k);b.onclick=()=>{cur=k;tabs();filterResults()};t.append(b)};
mk('ALL','全部',act.length);for(const[k,n]of Object.entries(CATS))mk(k,k.slice(1)+' '+n,act.filter(d=>d.cat===k).length)}
function filterResults(){
const q=$('q').value.trim().toLowerCase(),fa=$('fam').value,g=$('grade').value,co=$('coll').value,sa=$('showArch').checked;
const matches=DATA.filter(d=>(sa||d.status==='active')&&(cur==='ALL'||d.cat===cur)&&(!fa||d.family===fa)&&(!g||d.grade===g)&&(!co||d.collection===co)&&(!q||[d.office,d.project,d.method,d.note,d.theme,d.typ,d.id].join(' ').toLowerCase().includes(q)));
const groups=cur==='ALL'?[...Object.keys(CATS),'ARCHIVE']:[cur];
list=groups.flatMap(c=>matches.filter(d=>d.cat===c));
page=0;
draw();
}
const pagers=['pagesTop','pagesBottom'].map(id=>{
const nav=$(id);
const prev=document.createElement('button'),next=document.createElement('button'),label=document.createElement('span');
prev.type=next.type='button';
prev.textContent='← 上一页';
next.textContent='下一页 →';
for(const [button,step] of [[prev,-1],[next,1]]){
button.onclick=()=>{
page+=step;
draw();
if(id==='pagesBottom')$('count').focus();
else if(button.disabled)(step>0?prev:next).focus();
};
}
nav.append(prev,label,next);
return {nav,prev,next,label};
});
function draw(){
const pages=Math.ceil(list.length/PAGE_SIZE);
const start=page*PAGE_SIZE;
const visible=list.slice(start,start+PAGE_SIZE);
$('count').textContent=pages?`共 ${list.length} 张 · 显示第 ${start+1}–${start+visible.length} 张`:'没有符合条件的图片';
for(const {nav,prev,next,label} of pagers){
nav.hidden=pages<=1;
prev.disabled=page===0;
next.disabled=page+1>=pages;
label.textContent=`第 ${page+1} / ${pages} 页`;
}
const out=$('out');out.innerHTML='';
const groups=[...new Set(visible.map(d=>d.cat))];
groups.forEach(c=>{const its=visible.filter(d=>d.cat===c);const s=document.createElement('section');
s.innerHTML=`<h2>${c==='ARCHIVE'?'归档 · 低参考价值':c+' '+CATS[c]}<small>${its.length} 张</small></h2>`;const gr=document.createElement('div');gr.className='grid';
its.forEach(d=>{const b=document.createElement('button');b.className='card'+(d.status!=='active'?' arch':'');b.type='button';
b.innerHTML=`<div class="im"><img loading="lazy" src="${encodeURI(d.path)}" alt=""></div><div class="tx"><b></b><small></small><span class="tag ${d.grade}">${d.grade==='A'?'A 标杆':'B 参考'}</span><span class="tag"></span></div>`;
b.querySelector('b').textContent=d.project;b.querySelector('small').textContent=d.office+' ｜ '+d.method;b.querySelectorAll('.tag')[1].textContent=d.family||'';
b.onclick=()=>open_(list.indexOf(d));gr.append(b)});s.append(gr);out.append(s)})}
function open_(i){idx=(i+list.length)%list.length;const d=list[idx];$('im').src=encodeURI(d.path);$('im').alt=d.project;$('vi').textContent=`${idx+1} / ${list.length} · ${d.id}`;
$('dt').textContent=`${d.project} · ${d.theme||''}`;$('dm').textContent=[d.office,d.typ,d.cat==='ARCHIVE'?'归档':CATS[d.cat],d.method,d.family,d.grade+' 级',d.collection,d.added_by].filter(Boolean).join(' ｜ ');
$('dn').textContent=d.note+(d.archive_reason?`（归档原因：${d.archive_reason}）`:'');$('lo').href=encodeURI(d.path);$('so').style.display=d.source?'':'none';if(d.source)$('so').href=d.source;if(!$('v').open)$('v').showModal()}
$('pv').onclick=()=>open_(idx-1);$('nx').onclick=()=>open_(idx+1);$('cl').onclick=()=>$('v').close();
$('v').addEventListener('keydown',e=>{if(e.key==='ArrowLeft')$('pv').click();if(e.key==='ArrowRight')$('nx').click()});
$('f').addEventListener('input',filterResults);tabs();filterResults();
</script></body></html>'''
open(os.path.join(ROOT, '参考图库.html'), 'w', encoding='utf-8').write(PAGE.replace('__DATA__', data).replace('__CATS__', cats))
print('已生成 参考图库.html')
