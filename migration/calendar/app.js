const $ = s => document.querySelector(s)
const node = (tag,cls,text='') => {
  const n=document.createElement(tag)
  n.className=cls
  n.textContent=text
  return n
}
const iso=d=>d.toISOString().slice(0,10)
const parse=s=>new Date(s+'T00:00:00Z')
const now=()=>iso(new Date(Date.now()+8*3600000))
const shift=(s,n)=>iso(new Date(+parse(s)+86400000*n))
const weekday=s=>(parse(s).getUTCDay()+6)%7
const valid=s=>/^\d{4}-\d\d-\d\d$/.test(s)&&isFinite(parse(s))&&iso(parse(s))===s
let selected=new URLSearchParams(location.search).get('date')
if(!valid(selected)) selected=now()
let events=[], status='正在加载…'
const week='一二三四五六日', preview=$('#preview'), modal=$('dialog')
for(const w of week) $('.week').append(node('span','','周'+w))
function avatar(e){
  const a=e.avatar?node('img','avatar'):node('span','avatar',Array.from(e.publisher)[0])
  if(e.avatar){a.src=e.avatar;a.alt=''}
  return a
}
function details(box,e){
  const person=node('div','person')
  person.append(avatar(e),e.publisher)
  const title=node('h3','',e.title)
  if(box.id==='info') title.id='title'
  box.replaceChildren(person,title,node('div','meta',e.date+(e.deadline?' · 截止 '+e.deadline:'')),node('p','',e.details))
}
const hide=()=>preview.hidden=true
function eventButton(e,full=false){
  const title=e.title.replace(/^\d{4}年/,'')||e.title
  const compact=title.replace(/^个人(?=.{4})/,'').replace(/(提交|截止)$/,'').replace(/^(.{2})园费用(.{2})$/,'$1$2')
  const b=node('button','event'+(Number(e.date.slice(-2))%2?' teal':'')), label=node('span','label',full?e.title:title)
  if(!full)b.append(node('span','label short',compact))
  b.setAttribute('aria-label',[e.date,e.publisher,e.title,e.deadline?'截止 '+e.deadline:''].join(' '))
  b.setAttribute('aria-haspopup','dialog')
  if(full) label.append(node('span','meta',e.publisher+(e.deadline?' · 截止 '+e.deadline:'')))
  b.append(avatar(e),label)
  b.onmouseenter=()=>{
    if(!matchMedia('(hover:hover)').matches)return
    details(preview,e)
    preview.hidden=false
    const r=b.getBoundingClientRect()
    preview.style.left=Math.max(6,Math.min(r.left,innerWidth-preview.offsetWidth-6))+'px'
    preview.style.top=(r.bottom+preview.offsetHeight+8<innerHeight?r.bottom+5:Math.max(5,r.top-preview.offsetHeight-5))+'px'
  }
  b.onmouseleave=hide
  b.onclick=()=>{if(!full&&selected!==e.date){const idx=Array.from(b.parentElement.querySelectorAll('.event')).indexOf(b);select(e.date);document.querySelectorAll('.chosen .event')[idx]?.focus({preventScroll:true})}hide();details($('#info'),e);modal.showModal()}
  return b
}
$('#close').onclick=()=>modal.close()
document.addEventListener('keydown',e=>{if(e.key==='Escape')hide()})
window.addEventListener('scroll',hide)
function select(s,focus=false){
  if(!valid(s))return
  selected=s
  history.replaceState(null,'','?date='+s)
  render()
  if(focus) $('.chosen .day').focus()
}
function moveMonth(delta,focus=false){
  const d=parse(selected)
  d.setUTCMonth(d.getUTCMonth()+delta,1)
  const end=new Date(+d)
  end.setUTCMonth(end.getUTCMonth()+1,0)
  d.setUTCDate(Math.min(parse(selected).getUTCDate(),end.getUTCDate()))
  select(iso(d),focus)
}
function render(){
  hide()
  const [y,m,d]=selected.split('-').map(Number)
  $('#month').textContent=y+' 年 '+m+' 月'
  $('#date').textContent=m+'月'+d+'日 · 周'+week[weekday(selected)]
  const start=selected.slice(0,8)+'01', offset=weekday(start)
  const total=Math.ceil((offset+new Date(Date.UTC(y,m,0)).getUTCDate())/7)*7
  const grid=$('#days'), agenda=$('#agenda')
  grid.replaceChildren()
  agenda.replaceChildren()
  for(let i=0;i<total;i++){
    const s=shift(start,i-offset), chosen=s===selected
    const list=events.filter(e=>e.date===s)
    const cell=node('div','cell'+(chosen?' chosen':'')+(s.slice(0,7)!==start.slice(0,7)?' out':''))
    const b=node('button','day',Number(s.slice(-2)))
    b.tabIndex=chosen?0:-1
    b.setAttribute('aria-label',s+' 周'+week[i%7]+' '+list.length+'项安排')
    b.setAttribute('aria-pressed',chosen)
    if(s===now()) b.setAttribute('aria-current','date')
    b.onclick=()=>select(s,true)
    b.onkeydown=e=>{
      const step={ArrowRight:1,ArrowLeft:-1,ArrowUp:-7,ArrowDown:7}[e.key]
      if(step){e.preventDefault();select(shift(s,step),true)}
      if(['PageUp','PageDown'].includes(e.key)){e.preventDefault();moveMonth(e.key==='PageUp'?-1:1,true)}
    }
    cell.append(b)
    for(const e of list){
      cell.append(eventButton(e))
      if(chosen)agenda.append(eventButton(e,true))
    }
    grid.append(cell)
  }
  if(!agenda.children.length)agenda.append(node('div','empty',status||'当天暂无公开安排'))
}
$('#prev').onclick=()=>moveMonth(-1)
$('#next').onclick=()=>moveMonth(1)
$('#today').onclick=()=>select(now())
for(const b of document.querySelectorAll('nav button')) b.onclick=()=>{
  $('main').hidden=b.id==='project'
  $('#placeholder').hidden=b.id==='daily'
  for(const n of document.querySelectorAll('nav button'))n.setAttribute('aria-pressed',b===n)
}
render()
fetch('api/events',{credentials:'omit'}).then(r=>{
  if(!r.ok)throw Error()
  return r.json()
}).then(data=>{events=data;status='';render()}).catch(()=>{status='加载失败，请刷新重试';render()})
