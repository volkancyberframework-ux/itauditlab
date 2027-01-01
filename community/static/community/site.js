const $=(s,p=document)=>p.querySelector(s),all=(s,p=document)=>[...p.querySelectorAll(s)],root='/topluluk/',me=document.body.dataset.member;
const token=$('[name=token]');
if(token)token.value=location.hash.slice(1);
if(location.hash==='#search')$('#search input')?.focus()
async function api(url,data){
 const res=await fetch(url,{method:data?'POST':'GET',body:data,headers:{'X-CSRFToken':$('meta[name=csrf]').content,'X-Requested-With':'fetch'}})
 if(res.status===401){location.href=root+'giris/';throw Error()}
 if(!res.ok)throw Error('İşlem tamamlanamadı. Bilgileri, izinleri ve dosya boyutunu kontrol edin.')
 return res.json()
}
const post=(url,obj)=>api(url,new URLSearchParams(obj))
function toast(text,url){let a=$('#toast');if(!a)return;a.textContent=text;a.href=url||location.href;a.hidden=false;clearTimeout(a.timer);a.timer=setTimeout(()=>a.hidden=true,7000)}
window.addEventListener('unhandledrejection',e=>toast(e.reason.message))
let sound
document.addEventListener('click',e=>{
 if(e.target.closest('.del')&&!confirm('Silmek istediğinizden emin misiniz?'))e.preventDefault()
 if(document.body.dataset.sound==='1'&&!sound)sound=new AudioContext()
 if(e.target.matches('[name=desktop]')&&e.target.checked&&'Notification'in window)Notification.requestPermission()
})
$('#all')?.addEventListener('change',e=>all('[name=selected]').forEach(x=>x.checked=e.target.checked))
for(let b of all('.tool'))b.onclick=()=>{
 let a=$('textarea',b.closest('form')),v=a.value.slice(a.selectionStart,a.selectionEnd)||'metin'
 let text={'B':'**'+v+'**','İ':'*'+v+'*','•':'\n- '+v,'↗':null,'😊':'😊'}[b.textContent]
 if(text===null)text=prompt('https:// ile başlayan bağlantı')
 if(text)a.setRangeText(text,a.selectionStart,a.selectionEnd,'end')
 a.focus()
}
for(let a of all('article')){
 let id=a.dataset.id,thread=$('.thread',a),btn=$('.toggle',a),like=$('.like',a)
 let more=$('.more',a)
 if(more){$('.content',a).classList.add('short');more.onclick=()=>{$('.content',a).classList.remove('short');more.remove()}}
 $('.copy',a).onclick=async()=>{await navigator.clipboard.writeText(location.origin+root+'?id='+id);toast('Bağlantı kopyalandı')}
 let url=root+'yorum/?id='+id
 like.onclick=async()=>{let data=await post(url,{id,act:'like'});like.textContent='♥ '+data.total;like.classList.toggle('liked',data.liked)}
 async function load(data,page=1){let d=await api(url+'&page='+page,data);thread.innerHTML=d.html;btn.textContent='Yorumlar · '+d.count}
 btn.onclick=()=>{if(thread.innerHTML)thread.innerHTML='';else load()}
 thread.onsubmit=e=>{e.preventDefault();let d=new FormData(e.target);d.set('id',id);load(d)}
 thread.onclick=e=>{
 let b=e.target;if(b.dataset.page)return load(null,b.dataset.page)
 let act=b.dataset.action;if(!act)return
 let note=b.closest('.note'),comment=note.dataset.cid,body=''
 if(act==='reply'||act==='edit'){body=prompt(act==='reply'?'Yanıtınız':'Yorumu düzenle',act==='edit'?$('p',note).textContent:'');if(!body)return}
 if(act==='delete'&&!confirm('Yorum silinsin mi?'))return
 load(new URLSearchParams({id,act,comment,body}))
 }
}
let beat=0,last=null
async function pulse(){
 if(document.hidden)return
 let send=Date.now()-beat>=29500
 let d=await post(root+'nabiz/',{beat:send?'1':''});if(send)beat=Date.now()
 for(let [sel,val] of [['[data-msg]',d.messages],['[data-bell]',d.count],['[data-online]',String(d.online)]])all(sel).forEach(x=>x.textContent=val||'')
 let live=$('#live')
 if(live)live.replaceChildren(...d.people.map(p=>{let a=document.createElement('a'),img=new Image();img.src=root+'avatar/?id='+p.id;img.className='ava';a.append(img,p.name);a.className='person';a.href=root+'mesajlar/?id='+p.id;return a}))
 let x=d.latest
 if(x&&last!==null&&x.id>last&&window===top){
 toast(x.body+(x.url.includes('mesajlar')?' → Mesajlar':''),x.url)
 if(document.body.dataset.desktop==='1'&&window.Notification&&Notification.permission==='granted')new Notification('GRC Ustası',{body:x.body,tag:'grc'+x.id})
 if(sound){let o=sound.createOscillator(),v=sound.createGain();v.gain.value=.035;o.connect(v).connect(sound.destination);o.start();o.stop(sound.currentTime+.12)}
 }
 last=Math.max(last||0,x?.id||0)
}
if(me){pulse();setInterval(pulse,10000);document.addEventListener('visibilitychange',pulse)}
let dock=$('#dock')
if(dock)dock.onclick=()=>{let m=$('#mini');m.hidden=!m.hidden;m.replaceChildren();if(!m.hidden){let f=document.createElement('iframe');f.src=root+'mesajlar/?mini=1';m.append(f)}dock.textContent=m.hidden?'✉ Mesajlar':'Kapat ×'}
let form=$('#chat')
if(form){
 let typing=0
 form.elements.body.oninput=()=>{if(Date.now()-typing>3000){typing=Date.now();post(location.href,{act:'typing'})}}
 let hist=$('#history'),quote=$('#quote'),busy=false,end=false,seen=0
 async function update(older=false){
 if(busy||document.hidden||older&&end)return
 busy=true
 try{
 let url=new URL(location.href),anchor=older?hist.firstElementChild:hist.lastElementChild
 url.searchParams.set(older?'before':'after',anchor?.dataset.mid||0)
 let d=await api(url);$('#status').textContent=d.typing?'Yazıyor…':d.online?'Çevrimiçi':'Çevrimdışı'
 if(older&&!d.html)end=true
 let h=hist.scrollHeight,near=h-hist.scrollTop-hist.clientHeight<90
 if(d.html){hist.insertAdjacentHTML(older?'afterbegin':'beforeend',d.html);if(older)hist.scrollTop=hist.scrollHeight-h;else if(near)hist.scrollTop=hist.scrollHeight}
 all('.mine',hist).forEach(b=>{if(+b.dataset.mid<=d.read)$('i',b).textContent='Okundu'})
 let max=+(hist.lastElementChild?.dataset.mid||0)
 if(max>seen&&document.hasFocus()&&hist.scrollHeight-hist.scrollTop-hist.clientHeight<100){await post(location.href,{act:'read',last:max});seen=max}
 }finally{busy=false}
 }
 hist.onscroll=()=>{if(hist.scrollTop<25)update(true)}
 hist.onclick=e=>{if(e.target.matches('.reply')){let b=e.target.closest('.bubble');form.elements.reply.value=b.dataset.mid;quote.hidden=false;quote.textContent='× '+$('span',b).textContent.slice(0,50);form.elements.body.focus()}}
 quote.onclick=()=>{quote.hidden=true;form.elements.reply.value=''}
 form.onsubmit=async e=>{e.preventDefault();let btn=$('button:not([type])',form);btn.disabled=true;try{await api(location.href,new FormData(form));form.reset();document.getElementById('filename').hidden=true;quote.click();hist.scrollTop=hist.scrollHeight;await update()}finally{btn.disabled=false}}
 update();setInterval(()=>update(),4000)
}

if($('#conversations'))setInterval(async()=>{
 if(document.hidden||!$('#conversations').offsetWidth)return
 let url=new URL(location.href);url.searchParams.set('list',1)
 let d=await api(url)
 if($('#conversations').innerHTML!==d.html)$('#conversations').innerHTML=d.html
},12000)
if(form){
 const file=form.elements.file,remove=$('#filename')
 file.onchange=()=>{remove.hidden=!file.files.length;remove.textContent='× '+(file.files[0]?.name||'')}
 remove.onclick=()=>{file.value='';remove.hidden=true}
}
for(let a of all('.navicon,footer a'))if(a.pathname===location.pathname&&!a.hash)a.setAttribute('aria-current','page')
