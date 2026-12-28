const $=id=>document.getElementById(id),B=document.body,icons={left:'M3 4H21V20H3ZM9 4V20',right:'M5 3H19V21H5ZM9 8H15M9 12H15M9 16H13',tune:'M3 7H8M12 7H21M3 17H13M17 17H21M8 5H12V9H8ZM13 15H17V19H13Z',glass:'M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L21 21',spark:'M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3ZM19 2V8M16 5H22',ok:'M4 13L9 18L20 6',task:'M4 4H20V20H4ZM8 12L11 15L16 9',ask:'M8 8A4 4 0 1 1 14 11Q12 12 12 15M12 19V20',play:'M7 4L20 12L7 20Z',pause:'M8 5V19M16 5V19'}
function icon(i){return '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[i]+'"/></svg>'}
for(let id of ['left','right','tune','glass'])$(id).innerHTML=icon(id)+$(id).innerHTML;$('notetitle').innerHTML='<span style="color:#873de2">'+icon('spark')+'</span> AI-конспект'
let art='';for(let j=0;j<90;j++){let t=j/89;art+='<path d="M-20 '+(88+65*t)+' C160 '+(270-155*t)+' 184 '+(-126+408*t)+' 364 '+(116+15*t)+' S590 '+(290-400*t)+' 760 '+(60+106*t)+'" stroke="hsl('+(185+t*160)+' 100% 84%)" opacity=".58" stroke-width=".92" fill="none"/>'}$('wave').innerHTML=art
let defaults={l:266,r:340,fs:17,font:'Segoe UI',hideL:false,hideR:false,swap:false},cfg={...defaults},key='smysl-layout-v1'
try{Object.assign(cfg,JSON.parse(localStorage.getItem(key)||'{}'))}catch{}
function layout(){let w=innerWidth;let l=Math.min(cfg.l,w*.29),r=Math.min(cfg.r,w*.44);if(w>960&&!cfg.hideR&&!cfg.hideL){let excess=Math.max(0,l+r-(w-469));if(excess){l-=excess*.32;r-=excess*.68}}B.style.setProperty('--l',l+'px');B.style.setProperty('--r',r+'px');B.style.setProperty('--fs',cfg.fs+'px');B.style.fontFamily=cfg.font+',sans-serif';B.classList.toggle('offL',cfg.hideL);B.classList.toggle('offR',cfg.hideR);B.classList.toggle('swap',cfg.swap);$('left').setAttribute('aria-pressed',!cfg.hideL);$('right').setAttribute('aria-pressed',!cfg.hideR);$('size').textContent=cfg.fs+' px';$('font').value=cfg.fs;$('family').value=cfg.font;$('flip').checked=cfg.swap;try{localStorage.setItem(key,JSON.stringify(cfg))}catch{$('save').textContent='Браузер разрешает настройки только до закрытия страницы.'}}
$('font').oninput=e=>{cfg.fs=+e.target.value;layout()};$('family').onchange=e=>{cfg.font=e.target.value;layout()};$('flip').onchange=e=>{cfg.swap=e.target.checked;layout()};$('reset').onclick=()=>{cfg={...defaults};layout()};$('tune').onclick=()=>$('settings').showModal();$('left').onclick=()=>{cfg.hideL=!cfg.hideL;layout()};$('right').onclick=$('hide').onclick=()=>{cfg.hideR=!cfg.hideR;layout()}
for(let id of ['g1','g2']){let el=$(id);el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);let x=e.clientX,v=document.querySelector(id==='g1'?'aside':'section').offsetWidth;el.onpointermove=a=>{if(!el.hasPointerCapture(e.pointerId))return;let d=a.clientX-x;if(id==='g1')cfg.l=Math.max(175,Math.min(innerWidth*.29,v+d));else cfg.r=Math.max(245,Math.min(innerWidth*.44,v+(cfg.swap?d:-d)));layout()};el.onlostpointercapture=()=>el.onpointermove=null}}
window.onresize=layout;layout()
let audioTest
$('testSound').onclick=async()=>{
try{
 audioTest??=new AudioContext();await audioTest.resume()
 const a=audioTest,t=a.currentTime,o=a.createOscillator(),gain=a.createGain()
 o.frequency.value=480;gain.gain.setValueAtTime(0,t);gain.gain.linearRampToValueAtTime(.09,t+.04);gain.gain.linearRampToValueAtTime(.09,t+.83);gain.gain.linearRampToValueAtTime(0,t+.94)
 o.connect(gain);gain.connect(a.destination);o.start(t);o.stop(t+.96)
 $('testResult').textContent='Если слышен сигнал, звук из этой вкладки поступает на устройство вывода.'
}catch{$('testResult').textContent='Браузер заблокировал звук. Проверьте разрешение на воспроизведение в этой вкладке.'}}

let stopped=false;let selected='',items=[],busy=false,sending=false,attach=false,pending=0,renderKey=null,timer=0
const media=$('video'),videos=new Map()
const clock=t=>String(Math.floor(t/60)).padStart(2,'0')+':'+String(Math.floor(t%60)).padStart(2,'0')
const current=()=>items.find(m=>m.id===selected)
const day=m=>new Date(m.date).toLocaleString('ru-RU',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})
function node(tag,text,cls=''){let e=document.createElement(tag);e.className=cls;e.textContent=text;return e}
function choose(link=false){attach=link;pending=0;$('file').click()}
$('add').onclick=()=>choose()
$('pick').onclick=()=>choose(!!current()?.lines.length)
$('search').oninput=list
function list(){
 const root=$('list'),q=$('search').value.toLowerCase();root.replaceChildren()
 for(const m of items.filter(m=>m.name.toLowerCase().includes(q))){
  let b=node('button',m.name,m.id===selected?'chosen':'')
  b.append(node('small',day(m)+' · '+m.source+' · '+(m.stage||m.status)))
  b.onclick=()=>{selected=m.id;pending=0;renderKey=selected+items.map(x=>x.id+x.stage+x.status).join();list();display();if(innerWidth<=960)document.querySelector('article').scrollIntoView()}
  root.append(b)
 }
 if(!root.childElementCount)root.append(node('small',q?'Нет совпадений':'Здесь появятся ваши встречи.'))
}
const endpoint='' // DEPLOY_ENDPOINT
let code=''
const remote=!!endpoint
if(remote){
 $('stop').hidden=true
 $('access').showModal()
 $('access').oncancel=e=>e.preventDefault()
 $('login').onsubmit=e=>{e.preventDefault();code=$('code').value.trim();$('code').value='';$('access').close();refresh()}
 const logout=node('button','Выйти');logout.onclick=()=>location.reload();document.querySelector('.tools').append(logout)
}
async function apiFetch(path,options={}){
 const headers={...options.headers}
 if(remote)headers.Authorization='Bearer '+code
 const r=await fetch(endpoint+path,{...options,headers,cache:'no-store',redirect:'error'})
 if(remote&&r.status===403){code='';$('reason').textContent='Проверьте код и срок его действия.';if(!$('access').open)$('access').showModal()}
 return r
}
async function request(path,options){
 const r=await apiFetch(path,options)
 const data=await r.json()
 if(!r.ok)throw Error(data.detail||'Не удалось выполнить запрос')
 return data
}
function error(msg){$('err').textContent=msg}
function available(){
 $('import').disabled=sending
 $('add').disabled=sending
 $('retry').disabled=sending
 $('pick').disabled=(busy||sending)&&!current()?.lines.length
}
async function refresh(){if(stopped||(remote&&!code))return;
 clearTimeout(timer)
 try{
 const state=await request('/api')
 items=state.items;busy=state.busy
 if(!current())selected=items[0]?.id||''
 available()
 const key=selected+items.map(x=>x.id+x.stage+x.status).join()
 if(key!==renderKey){renderKey=key;list();display()}
 }catch(e){if(remote)error('Нет связи с сервером обработки.');else error('Нет соединения с локальным приложением. Откройте «Старт.cmd» и обновите страницу.')}
 if(!stopped)timer=setTimeout(refresh,busy?1100:5500)
}
function connect(){
 const m=current()
 if(m?.lines.length&&!videos.has(selected)&&!loading.has(selected))loadVideo(selected)
 const link=videos.get(selected)
 if(!media.hidden&&media.getAttribute("src")!==link)media.pause()
 if(media.getAttribute('src')!==link){
  if(link)media.src=link
  else if(media.hasAttribute('src')){media.removeAttribute('src');media.load()}
 }
 media.hidden=!link;$('demo').hidden=!!link
 $('pick').textContent=current()?.lines.length?'Подключить оригинал':'Выбрать видео'
}
const loading=new Set()
async function loadVideo(id){
 loading.add(id)
 try{
  const r=await apiFetch('/video/'+id)
  if(!r.ok)throw Error()
  const file=await r.blob()
  if(selected===id&&!videos.has(id)){remember(id,file);connect()}
 }catch{if(selected===id)error('Подключите оригинал для воспроизведения.')}
 finally{loading.delete(id)}
}
function remember(id,file){if(videos.size>=3){const first=videos.keys().next().value;URL.revokeObjectURL(videos.get(first));videos.delete(first)}if(videos.has(id))URL.revokeObjectURL(videos.get(id));videos.set(id,URL.createObjectURL(file))}
function display(){
 const m=current()
 $('name').textContent=m?.name||'Новая встреча';$('name').title=$('name').textContent
 $('meta').textContent=m?[day(m),m.source,m.duration?clock(m.duration):'',m.status].filter(Boolean).join(' · '):'Видео с компьютера · MP4 или WebM'
 $('status').textContent=m?.stage||''
 $('retry').hidden=m?.status!=='Ошибка'
 $('retry').textContent=m?.lines.length?'Повторить анализ':'Выбрать заново'
 error(m?.error||'')
 connect()
 const box=$('lines'),notes=$('notes'),exports=$('exports')
 box.replaceChildren();notes.replaceChildren();exports.replaceChildren()
 $('follow').hidden=!m?.lines.length
 $('desc').textContent=m?.notes?'Qwen3 · Сверяйте выводы по отметкам':'Краткое содержание и три раздела'
 if(!m?.lines.length)box.append(node('p',m?.stage?'Распознавание начнётся автоматически. После обработки нажмите на время, чтобы проверить услышанное.':'Выберите запись встречи. Текст с временными отметками появится здесь.','muted'))
 else{
  for(const [i,x] of m.lines.entries()){
    const row=node('div','','cue'),button=node('button',clock(x.start))
    button.onclick=()=>jump(i);row.append(button,node('span',x.text));box.append(row)
  }
  for(const [i,title] of ['Текст · TXT','Конспект · MD','JSON'].entries()){
    if(i===1&&!m.notes)continue
    let a=node('a',title);a.href='/files/'+m.id+'/'+i;a.download='';if(remote)a.onclick=async e=>{
      e.preventDefault();try{const r=await apiFetch('/files/'+m.id+'/'+i);if(!r.ok)throw Error()
      const d=node('a','');d.href=URL.createObjectURL(await r.blob());d.download=['Расшифровка.txt','Конспект.md','Данные.json'][i];d.click();setTimeout(()=>URL.revokeObjectURL(d.href),30000)
      }catch{error('Не удалось скачать файл.')}
    };exports.append(a)
  }
 }
 if(!m?.notes){
   notes.append(node('p',m?.stage?'Конспект появится после распознавания речи.':m?.error?'После исправления ошибки повторите обработку.':'Здесь вы увидите, о чём говорили, что решили, какие задачи наметили и что осталось открытым.','muted'))
   return
 }
 const intro=node('div','','summary');intro.append(node('h3','Краткое содержание'),node('p',m.notes.summary));notes.append(intro)
 for(const [k,title,glyph,color] of [['decisions','Решения','ok','#d6f7ed'],['tasks','Задачи','task','#e5efff'],['questions','Открытые вопросы','ask','#fff0d4']]){
   const block=node('div','','block'),h=node('h3',title),mark=node('span','','ico');mark.innerHTML=icon(glyph);mark.style.background=color;h.prepend(mark);block.append(h)
   for(const q of m.notes[k]){
    let p=node('p',q.text),b=node('button',clock(m.lines[q.line-1].start),'stamp')
    b.onclick=()=>jump(q.line-1);p.append(b);block.append(p)
   }
   if(!m.notes[k].length)block.append(node('small','Не упомянуто'))
   notes.append(block)
 }
 highlight(0,true)
}
function highlight(i,scroll){
 const box=$('lines'),el=box.children[i];if(!el)return
 let last=box.querySelector('.live')
 if(last!==el){last?.classList.remove('live');el.classList.add('live')}
 if(scroll||last!==el){
  let r=el.getBoundingClientRect(),a=box.getBoundingClientRect()
  if(scroll||r.top<a.top||r.bottom>a.bottom)box.scrollTop+=r.top-a.top-Math.max(0,(a.height-r.height)/2)
 }
}
function jump(i){
 const t=current().lines[i].start;highlight(i,true)
 if(!videos.has(selected)){attach=true;pending=t;$('file').click();return}
 media.currentTime=t;media.play().catch(()=>error('Нажмите ▶ на видеоплеере.'))
 if(innerWidth<=960)document.querySelector('article').scrollIntoView()
}
function active(){return current()?.lines.findLastIndex(x=>x.start<=media.currentTime)??-1}
media.ontimeupdate=()=>highlight(active(),false)
$('follow').onclick=()=>highlight(active(),true)
media.onerror=()=>{if(media.hasAttribute('src'))error('Браузер не смог открыть видео. Попробуйте MP4 с H.264 или WebM с VP9.')}
async function finish(result,f){
 $('search').value=''
 renderKey=null
 if(result.existing){
  await refresh()
  const m=items.find(x=>x.id===result.existing)
  const b=node('button',m?.notes?'Открыть готовый конспект':'Открыть встречу')
  b.onclick=()=>{selected=result.existing;$('url').value='';pending=0;renderKey=null;$('notice').textContent='Повторная обработка не требуется.';refresh()}
  $('notice').replaceChildren('Такая запись уже есть. ',b)
 }else{
  selected=result.id;pending=0
  if(f)remember(selected,f)
  await refresh()
  $('notice').textContent=current()?.error||'Запись добавлена.'
  if(!f&&!current()?.error)$('url').value=''
 }
}
$('cloud').onsubmit=async e=>{
 e.preventDefault();if(sending)return
 sending=true;available();$('notice').textContent='Получение файла…'
 try{const r=await request('/cloud',{method:'POST',headers:{'X-Smysl':'pro'},body:$('url').value.trim()});await finish(r)}
 catch(e){$('notice').textContent=e.message}
 finally{sending=false;available()}
}
$('file').onchange=async e=>{
 const f=e.target.files[0];e.target.value='';if(!f)return
 if(!/\.(mp4|webm)$/i.test(f.name)||f.size>512*1024**2)return error('Выберите MP4 или WebM до 512 МБ.')
 if(attach){
  const m=current()
  if(!m||m.name!==f.name||m.size!==f.size)return error('Проверьте имя и размер оригинала. Для новой встречи нажмите «Открыть видео».')
  error(m.error);remember(selected,f);connect();media.currentTime=pending;if(pending)media.play().catch(()=>{});return
 }
 if(sending)return
 sending=true;available();error('');$('status').textContent='Получение файла…'
 try{
  const result=await request('/upload?name='+encodeURIComponent(f.name),{method:'POST',headers:{'X-Smysl':'pro'},body:f})
  await finish(result,f)
 }catch(e){error(e.message);$('status').textContent=''}
 finally{sending=false;available()}
}
$('retry').onclick=async()=>{
 if(!current().lines.length)return choose()
 sending=true;available()
 try{await request('/retry/'+selected,{method:'POST',headers:{'X-Smysl':'pro'}});await refresh()}catch(e){error(e.message)}
 finally{sending=false;available()}
}
refresh()


$('stop').onclick=async()=>{
 if(sending||busy){$('testResult').textContent='Завершите обработку текущей записи.';return}
 try{
  await request('/stop',{method:'POST',headers:{'X-Smysl':'pro'}})
  stopped=true;clearTimeout(timer);media.pause();$('settings').close()
  const msg=node('article','')
  msg.append(node('h1','Работа завершена'),node('p','Записи сохранены. Можно закрыть вкладку. Для нового запуска откройте «Старт.cmd».'))
  document.body.replaceChildren(msg)
 }catch(e){$('testResult').textContent=e.message}
}
