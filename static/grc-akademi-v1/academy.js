const $=s=>document.querySelector(s),app=$('#app'),dialog=$('dialog')
let saved,scope,data,target=4,filter='Tümü'
const store=()=>localStorage[scope+'progress']=JSON.stringify(saved)
const shapes={user:'M3 21v-1a7 7 0 0 1 7-7h4a7 7 0 0 1 7 7v1 M16 6a4 4 0 1 1-8 0 4 4 0 0 1 8 0',lock:'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',play:'M9 7l8 5-8 5z M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0',done:'M4 12l5 5L20 6',pdf:'M6 2h8l5 5v15H5V2z M14 2v6h5 M8 13h7m-7 4h5',dl:'M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4',arrow:'M4 12h16m-7-7 7 7-7 7',code:'M4 5l7 7-7 7m9-1h8',book:'M2 5q5-2 10 1 5-3 10-1v15q-5-2-10 1-5-3-10-1z M12 6v15'}
const ic=k=>'<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+shapes[k]+'"/></svg>'
const progress=p=>p.lessons.filter(l=>saved.done.includes(l.id)).length
const num=i=>String(i).padStart(2,'0')

function locate(id){return data.programs.findIndex(p=>p.lessons.some(l=>l.id===id))}
function clock(s){
 if(s==null)return '—'
 const n=Math.round(s)
 return (n>=3600?Math.floor(n/3600)+':':'')+num(Math.floor(n/60)%60)+':'+num(n%60)
}
function lengthText(s){
 if(s==null)return 'Süre hesaplanamadı'
 const n=Math.round(s)
 return [n>=3600?Math.floor(n/3600)+' sa':'',Math.floor(n/60)%60?Math.floor(n/60)%60+' dk':'',n%60?n%60+' sn':''].filter(Boolean).join(' ')
}
const modal=$('#window')
const price=(cents=data.amount)=>(cents/100).toLocaleString('tr-TR',{minimumFractionDigits:cents%100?2:0})+' USD'
const offerTitle=()=> data.amount==null?'Tümüne eriş':(data.profile?.renew?'Erişimi yenile':'Tümüne eriş')+' · '+price()
const bootcampEdition='2027'
const programTitle=p=>p.bootcamp?p.name+' ('+bootcampEdition+')':p.name
const packageScope='9.700+ vaka ve 200+ saat eğitim içeriği'
const zoomSupport='1 yıl boyunca sınırsız birebir Zoom görüşmesi'
const catalogSize=()=>data.programs.filter(p=>p.bootcamp).length+' bootcamp ve '+data.programs.filter(p=>!p.bootcamp).length+' tamamlayıcı eğitim'
const expiry=()=>new Date(data.profile.until).toLocaleDateString('tr-TR',{dateStyle:'long'})
const trialNote=()=>data.mode==='demo'?'<p class="demoNote">Yerel önizleme · Gerçek ödeme alınmaz.</p>':data.mode==='test'?'<p class="demoNote">Stripe test ortamı · Gerçek ödeme alınmaz.</p>':''
function show(title,html){
 hideLoader()
 $('.viewer video')?.pause()
 dialog.classList.remove('award-dialog')
 $('#status').textContent=''
 modal.innerHTML='<div class="kicker dialog-brand">'+$('.logo').innerHTML+'</div><h2 id="dialog-title">'+title+'</h2>'+html
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
}
async function request(url,fields){
 const res=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('meta[name=csrf-token]')?.content||''},body:JSON.stringify(fields||{})})
 const x=await res.json().catch(()=>({error:'Lütfen sayfayı yenileyip tekrar dene.'}))
 if(!res.ok)throw Error(x.error||'İşlem tamamlanamadı. Tekrar deneyebilirsin.')
 return x
}
async function busy(el,fn){
 if(el.disabled)return
 const icon=document.createElement('span')
 icon.innerHTML=mascot('orbit')
 el.prepend(icon)
 el.disabled=true;el.setAttribute('aria-busy','true');$('#status').textContent=''
 try{await fn()}catch(err){$('#status').textContent=err.message}
 finally{icon.remove();el.disabled=false;el.removeAttribute('aria-busy')}
}
function auth(register,after){
 if(data.mode==='showcase')return pay(target)
 const title=register?'Başvuru hesabı oluştur':'Başvuru hesabına giriş'
 show(title,'<p>'+(data.mode==='demo'?'Bu bilgisayarda denemek için örnek bir e-posta ve farklı bir parola kullan. Mevcut grcustasi.com hesabından bağımsızdır.':'GRC Ustası Akademi hesabınla derslerine eriş.')+'</p><form id="auth"><label>E-posta<input required type="email" autocomplete="email" maxlength="254" placeholder="ad@ornek.com"></label><label>Parola<input type="password" required minlength="10" maxlength="160" placeholder="En az 10 karakter" autocomplete="'+(register?'new':'current')+'-password"></label><button class="btn">'+(register?'Hesap oluştur':'Giriş yap')+ic('arrow')+'</button></form><button class="switch">'+(register?'Zaten hesabım var':'Yeni hesap oluştur')+'</button>')
 const form=$('#auth')
 const login=$('#account').cloneNode(false)
 login.removeAttribute('id');login.className='student-route'
 login.textContent='Mevcut öğrenci misin? Öğrenci girişine git ↗'
 form.before(login)
 form.querySelector('input').focus()
 $('.switch').onclick=()=>auth(!register,after)
 form.onsubmit=e=>{
  e.preventDefault()
  busy(form.querySelector('button'),async()=>{
   await request(register?'/academy/register':'/academy/login',{email:form.elements[0].value,password:form.elements[1].value})
   await load()
   dialog.close()
   if(typeof after==='function'){route();after()}
   else if(after&&!data.access){const dest=target;route();pay(dest)}
   else if(after)resume()
   else{history.replaceState(null,'',data.access?'/#egitimlerim':'/#programlar');route()}
  })
 }
}
function account(){
 if(!data.profile)return auth(false,false)
 show('Hesabım','<p id="mail"></p><div class="state">'+(data.access?(data.profile.until?'Erişim bitişi · '+expiry():'Tüm eğitimlere erişimin açık'):data.profile.renew?'Erişim süren doldu. %70 indirimle yenileyebilirsin.':'Ders önizlemeleri · 15 saniye')+'</div><button class="btn" id="continue">'+(data.access?'Eğitimlerime git':passLabel())+'</button><button class="switch">Çıkış yap</button>')
 $('#mail').textContent=data.profile.email
 $('#continue').onclick=()=>{dialog.close();if(data.access)location.hash='egitimlerim';else pay(4)}
 $('.switch').onclick=()=>busy($('.switch'),async()=>{await request('/academy/logout');history.replaceState(null,'','/');location.reload()})
}
function passLabel(){
 return '<strong>'+offerTitle()+'</strong><small>1 yıllık erişim · Tek ödeme</small>'
}
function resume(){
 dialog.close()
 history.replaceState(null,'','/#ders/'+target)
 route()
}
function rememberWaitlist(joined=false){
 try{localStorage.grcWaitAfter=String(Date.now()+(joined?180:7)*86400000)}catch{}
}
function openWaitlist(index){
 const program=Number.isInteger(index)?data.programs[index]:null
 rememberWaitlist()
 show('GRC Ustası yenilenen yüzüyle <span class="launch-date">1 Ocak 2027’de!</span>',`<section class="wait-panel">
  <div class="wait-welcome">${mascot('mail')}<p>Bekleme listesine katıl, indirim ve imkânlardan faydalan.</p></div>
  ${program?'<div class="wait-program"></div>':''}
  <form id="wait-form">
   <label>E-posta adresin<input required type="email" name="email" maxlength="254" autocomplete="email" placeholder="ad@ornek.com"></label>
   <input type="text" name="website" hidden tabindex="-1" autocomplete="off">
   <label class="wait-consent"><input required type="checkbox" name="consent"><span>GRC Ustası’nın yeni bootcamp kontenjanları için bana e-posta göndermesini kabul ediyorum.</span></label>
   <button class="btn">Bekleme listesine katıl ${ic('arrow')}</button>
   <small><a href="https://www.grcustasi.com/yasal/kvkk/" target="_blank" rel="noopener noreferrer">KVKK Aydınlatma</a> · <a href="https://www.grcustasi.com/yasal/gizlilik/" target="_blank" rel="noopener noreferrer">Gizlilik</a></small>
  </form></section>`)
 const form=$('#wait-form'),btn=form.querySelector('button')
 if(program){
  $('.wait-program').textContent=programTitle(program)
  const info=document.createElement('details')
  info.className='wait-info'
  info.innerHTML=`<summary>Programda neler var?</summary>
   <div class="wait-meta">${lessonSummary(program)}</div>${!program.bootcamp?'<small class="scope-hint">Ders sayısı müfredatın hedef kapsamını gösterir.</small>':''}<p></p>
   <ul class="scope-topics"></ul><a class="channel-link" target="_blank" rel="noopener noreferrer">YouTube’da izle ↗</a>`
  info.querySelector('p').textContent=outcomes[index]||program.desc
  for(const lesson of program.lessons){
   const li=document.createElement('li')
   li.innerHTML=ic('done')
   li.append(document.createTextNode(lesson.title))
   info.querySelector('ul').append(li)
  }
  const channel=$('.academy-end .grc-social a')
  info.querySelector('a').href=channel.href
  info.querySelector('a').prepend(channel.querySelector('svg').cloneNode(true))
  form.after(info)
 }
 form.onsubmit=async e=>{
  e.preventDefault()
  if(btn.disabled)return
  const values=Object.fromEntries(new FormData(form))
  const old=btn.innerHTML
  btn.disabled=true;btn.setAttribute('aria-busy','true')
  btn.innerHTML=mascot('orbit')+'Kaydediliyor…'
  $('#status').textContent=''
  try{
   if(data.mode==='showcase'){
    const result=await request('/akademi-vitrin/bekleme/',{...values,consent:form.elements.consent.checked,program:program?index:null})
    form.dataset.status=result.pending?'queued':'saved'
    rememberWaitlist(true)
   }
   if(!form.isConnected||!dialog.open)return
   const copy=data.mode==='showcase'?'Yeni grup açıldığında e-posta adresine haber vereceğim.':'Yerel önizleme. Gerçek kayıt ve bildirim yalnızca grcustasi.com üzerinde çalışır.'
   show(data.mode==='showcase'?(form.dataset.status==='queued'?'Kaydını aldım.':'Bekleme listesindesin!'):'Önizleme tamamlandı',`<section class="wait-panel wait-success" role="status">${mascot('cheer')}<p>${copy}</p><button class="btn">Tamam</button></section>`)
   $('.wait-success button').onclick=()=>dialog.close()
   $('.wait-success button').focus()
  }catch(err){
   if(form.isConnected)$('#status').textContent=err.message
  }finally{btn.disabled=false;btn.removeAttribute('aria-busy');btn.innerHTML=old}
 }
}
function offerWaitlist(){
 if(data.access||data.profile||data.signedIn||dialog.open||!['','#programlar'].includes(location.hash))return
 try{if(Number(localStorage.grcWaitAfter)>Date.now())return}catch{}
 const timer=setTimeout(()=>{
  if(document.hidden||dialog.open||kilitOpened()||$('nav.open')||scrollY>140||!['','#programlar'].includes(location.hash))return
  openWaitlist()
 },4500)
 window.addEventListener('pointerdown',()=>clearTimeout(timer),{once:true})
 window.addEventListener('keydown',()=>clearTimeout(timer),{once:true})
}

function kilitOffer(){
 const box=document.createElement('div')
 box.className='kilit-gift'
 box.innerHTML='<strong>'+mascot('cheer')+'Sana özel %10 indirim açıldı!</strong><span>İlk yıl <s>'+price()+'</s> <b>'+price(data.kilit.discount)+'</b></span>'
 if(data.kilit.url&&/^https:\/\//.test(data.kilit.url)){
  const link=document.createElement('a')
  link.href=data.kilit.url;link.target='_blank';link.rel='noopener noreferrer'
  link.textContent='İndirimimi kullan ↗';box.append(link)
 }else box.insertAdjacentHTML('beforeend','<small>İndirim bağlantısı henüz hazır değil.</small>')
 return box
}
function pay(id,planning=false){
 target=locate(id)>=0?id:4
 if(data.access)return account()
 const list=[catalogSize(),packageScope,planning?null:zoomSupport,'Sürekli güncellenen içerikler, soru bankası ve ders PDF’leri','Koşulları tamamladığında bitirme sertifikası']
 const state=data.profile?.renew?'approved':data.profile?.admission||'none'
 const label={none:data.profile?'Başvuru formunu aç':'Başvuruya başla',pending:'Başvuru durumunu yenile',declined:'Kapat',approved:data.mode==='demo'?'Tam erişimi dene':'Ödemeye geç · '+price()}
 const note={
  none:'Öğrenciler uygunluk değerlendirmesiyle seçilir. Başvurun onaylandığında ödeme yapabilirsin.',
  pending:'Başvurun değerlendiriliyor. Sonucu bu ekrandan takip edebilirsin.',
  declined:'Başvurun bu dönem için uygun bulunmadı. Ödeme alınmadı.',
  approved:data.profile?.renew?'Yenileme indirimin uygulandı. Yeni erişim süren ödeme gününde başlar.':'Başvurun onaylandı. Tüm eğitimlere bir yıl erişebilirsin.'
 }
 const aiOffer=!data.aiEnabled?"":`<div class="ai-offer">${mascot('study')}<div><span>15 Ocak’tan itibaren</span><strong>Sınırsız Kilit Kafa AI kullanımı</strong><p>“Sahada öğrendiklerimi Kilit Kafa’ya öğrettim. Vaka çözerken sorularını ona da sorabileceksin.”</p><b>Volkan Güler · CISA, CISM</b></div></div>`
 const fee=data.amount==null?"":`<div class="total"><strong>${price()}</strong><span>1 yıl için tek ödeme<br>Otomatik yenileme yok</span></div><p class="renew-note">İkinci yıldan itibaren <b>%70 indirimle yılda ${price(data.renewal)}</b></p>`
 show(planning?meetingLabel:data.profile?.renew?'Erişimini bir yıl yenile':'Tüm bootcamp’lere yıllık erişim',fee+(planning?'<p class="meeting-copy">Bir yıl boyunca Zoom’da sınırsız birebir görüşebiliriz. Kaydın tamamlandığında takvimden sana uygun gün ve saati seçebilirsin.</p>':'')+aiOffer+'<ul>'+list.filter(Boolean).map(t=>'<li>'+ic('done')+t+'</li>').join('')+'</ul><p class="admission '+state+'">'+note[state]+'</p>'+trialNote()+'<button id="purchase" class="btn">'+(data.mode==='closed'?'Kayıtlar kapalı':label[state])+ic('arrow')+'</button>'+(state==='declined'?'':'<button class="switch">'+(data.profile?'Kapat':'Başvuru hesabıma giriş yap')+'</button>'))
 if(data.mode==='showcase'){
  const btn=$('#purchase')
  $('.switch').remove()
  $('.admission').textContent='Öğrenci kabulü uygunluk değerlendirmesine bağlıdır.'
  if(!data.aiEnabled||data.amount==null){btn.remove()}else if(data.kilit){
   btn.replaceWith(kilitOffer())
  }else{
   btn.innerHTML='Kilit Kafa’dan sürprizini al '+ic('arrow')
   btn.onclick=()=>{dialog.close();openKilit()}
  }
  if(planning){
   const contact=document.createElement('a')
   contact.className='btn meeting-mail'
   contact.href='mailto:volkan@grcustasi.com?subject='+encodeURIComponent('Birebir Zoom görüşmesi · '+data.programs[locate(target)].name)+'&body='+encodeURIComponent('Merhaba Volkan, '+data.programs[locate(target)].name+' için birebir görüşmeler hakkında bilgi almak istiyorum.')
   contact.innerHTML='Volkan’a görüşme talebi yaz '+ic('arrow')
   $('.meeting-copy').after(contact)
   const back=document.createElement('button')
   back.className='switch';back.textContent='Bekleme listesine dön'
   back.onclick=()=>openWaitlist(locate(target))
   contact.after(back)
  }else{
   $('.admission').insertAdjacentHTML('afterend','<button class="btn wait-join">Bekleme listesine katıl '+ic('arrow')+'</button>')
   $('.wait-join').onclick=openWaitlist
   btn.classList.remove('btn');btn.classList.add('switch')
  }
  return
 }
 $('#purchase').disabled=data.mode==='closed'
 $('#purchase').onclick=()=>busy($('#purchase'),async()=>{
  if(!data.profile)return auth(true,true)
  if(state==='none')return application()
  if(state==='declined')return dialog.close()
  if(state==='pending'){
   await load()
   if(data.access){route();return resume()}
   pay(target)
   if(data.profile?.admission==='pending')$('#status').textContent='Henüz yeni bir karar yok.'
   return
  }
  const r=await request('/checkout?lesson='+target+'&quote='+data.amount)
  if(r.url){location.assign(r.url);return}
  await load()
  if(data.access)resume();else throw Error('Ödeme doğrulanamadı.')
 })
 if($('.switch'))$('.switch').onclick=()=>{if(!data.profile)return auth(false,true);dialog.close()}
}
function application(){
 show('Öğrenci başvurusu','<p>Deneyimini ve hedefini kısaca anlat. Başvurunu değerlendirdikten sonra sonucu hesabında paylaşacağız.</p><form id="apply"><label>Adın ve soyadın<input name="name" required minlength="2" maxlength="80" autocomplete="name"></label><label>Deneyimin ve öğrenme hedefin<textarea name="motivation" required minlength="10" maxlength="750" rows="5" placeholder="Şu an hangi alanda çalışıyorsun? Hangi becerini geliştirmek istiyorsun?"></textarea></label><button class="btn">Başvuruyu gönder'+ic('arrow')+'</button></form><button class="switch">Geri dön</button>')
 const form=$('#apply')
 $('.switch').onclick=()=>pay(target)
 form.onsubmit=e=>{
  e.preventDefault()
  busy(form.querySelector('button'),async()=>{
   const result=await request('/apply',Object.fromEntries(new FormData(form)))
   data.profile.admission=result.state
   pay(target)
  })
 }
}
$('.close').onclick=()=>dialog.close()
dialog.onclose=()=>{if(!dialog.open){if(['#erisim','#giris'].includes(location.hash))history.replaceState(null,'','/#programlar')}}
function go(id){
 const l=data.programs[locate(id)]?.lessons.find(a=>a.id===id)
 if(!l)return
 location.hash='ders/'+id
}
function scene(key,alt){
 return `<div class="scene-frame"><img src="/static/grc-akademi-v1/sekmeler/${key}.jpg" width="1536" height="1024" alt="Volkan Güler ve Kilit Kafa ${alt}" fetchpriority="high"></div>`
}

// Program scope is editorial. Never use the public preview count for the curriculum,
// or curriculum figures to compute a student's progress or award eligibility.
const curriculum={
 'CISA Bootcamp':'40 ders (33+ saat)',
 'CISM Bootcamp':'40 ders (33+ saat)',
 'GRC Bootcamp':'172 ders (80 saat)',
 'OT Güvenliği Bootcamp':'186 ders (150 saat)',
 'NIST CSF 2.0':'12 ders','COBIT 2019':'12 ders','CIS Controls v8.1':'12 ders',
 'ISO 27001':'12 ders','ISO/IEC 27002':'12 ders',
 'Yapay Zekâ Yönetişimi Bootcamp':'22 ders (20 saat)',
 'Olay Müdahalesi Bootcamp':'25 ders (24 saat)',
 'İş Sürekliliği Bootcamp':'20 ders (18 saat)',
 'Veri Mahremiyeti Bootcamp':'18 ders (16 saat)',
 'BT Denetimi':'20 ders',
 'Denetimde Yapay Zekâ':'16 ders',
 'Siber Güvenlik Kariyeri':'10 ders',
 'Teknik İngilizce':'18 ders',
 'Bulut Denetimi':'16 ders',
 'Veri Analitiği':'18 ders',
 'Tedarikçi Riski':'14 ders',
 'Kimlik ve Erişim':'15 ders',
 'Log Analizi':'14 ders',
 'Bulgu Yazımı':'11 ders',
 'Yama Yönetimi':'10 ders'
}
function lessonSummary(p){
 return (curriculum[p.name]||'Uygulamalı eğitim')+' · Birebir destek'
}
function heroPoints(){
 const rows=[
  ['incele',packageScope,'Kanıtları incele, riski değerlendir, karar ver.'],
  ['oku',catalogSize(),zoomSupport+'.'],
  ['kutla','Özel eğittiğim asistan Kilit Kafa','15 Ocak’tan itibaren sınırsız AI kullanımı.']
 ]
 return '<div class="hero-points">'+rows.map(([pose,label,copy])=>`<div>${mascot(({incele:'inspect',oku:'study',kutla:'cheer'})[pose])}<span><b>${label}</b><small>${copy}</small></span></div>`).join('')+'</div>'
}
const meetingLabel='Volkan’la birebir görüşme planla'
function meeting(id){
 if(!data.access)return pay(id,true)
 const p=data.programs[locate(id)],l=p.lessons.find(l=>l.id===id)
 const draft=encodeURIComponent('Merhaba Volkan, '+p.name+' programındaki “'+l.title+'” dersi için birebir Zoom görüşmesi planlamak istiyorum. Uygun gün ve saatlerim…')
 const href=data.phone?'https://wa.me/'+data.phone+'?text='+draft:'mailto:volkan@grcustasi.com?subject=Birebir%20Zoom%20görüşmesi&body='+draft
 show(meetingLabel,`<p>Yıllık paketine sınırsız birebir Zoom görüşmesi dahil. Görüşmek istediğin konuyu ve sana uygun gün ve saatleri Volkan’a ilet.</p><a class="btn" href="${href}" target="_blank" rel="noopener">${data.phone?'WhatsApp’ı aç':'E-posta taslağını aç'} ${ic('arrow')}</a>`)
}
// Each example outcome belongs to one of the public programs, not a lesson preview.
const outcomes=[
 'Bir erişim kontrolünü test edip bulgunu ve takip adımlarını yazacaksın.',
 'Bir varlık için risk kaydı hazırlayıp kontrolünü ve risk yanıtını belirleyeceksin.',
 'Üretim hattındaki kritik bağımlılıkları haritalayıp kesintiye karşı bir tatbikat tasarlayacaksın.',
 'Bir denetim için örneklem seçip topladığın kanıtların hangi sonucu desteklediğini açıklayacaksın.',
 'Bir güvenlik programının önceliklerini belirleyip risk kararlarını yönetime sunacaksın.',
 'Kapsamdan başlayarak uygulanabilirlik bildirimi için kontrol seçimlerini gerekçelendireceksin.',
 'Tekrarlanan kayıtları ayıklayıp yapay zekâ çıktısındaki yanlış alarmları inceleyeceksin.',
 'Hedef rolüne uygun bir portföy hazırlayıp mülakatta bir projeni anlatacaksın.',
 'İngilizce kanıt talebi yazıp bir denetim görüşmesinde bulgunu açıklayacaksın.',
 'Bulut hizmetlerini sorumlularıyla eşleştirip erişim ve maliyet kayıtlarını inceleyeceksin.',
 'İki kaynaktaki verileri eşleştirip aykırı kayıtları ve etkilerini raporlayacaksın.',
 'Bir tedarikçinin hizmet taahhütlerini inceleyip çıkış planındaki eksikleri belirleyeceksin.',
 'Bir modelin sürümlerini karşılaştırıp hangi kararlarda insan onayı gerektiğini belirleyeceksin.',
 'Olay kayıtlarından zaman çizelgesi çıkarıp kime, ne zaman bilgi vereceğini planlayacaksın.',
 'Bir kesinti senaryosu için kurtarma hedefleri belirleyip tatbikat sonuçlarını değerlendireceksin.',
 'Veri akışını çizip hangi alanların silinmesi veya maskelenmesi gerektiğine karar vereceksin.',
 'Görev değişikliği sonrasında açık kalan yetkileri belirleyip erişim teyidi hazırlayacaksın.',
 'Farklı kaynaklardaki olay kayıtlarını eşleştirip zaman çizelgesindeki boşlukları bulacaksın.',
 'Bir gözlemi kanıta bağlayıp etkisi ve kapanış ölçütü net bir bulgu yazacaksın.',
 'Yama kayıtlarını inceleyip kurulumun doğrulanmadığı sistemleri ve istisnaları belirleyeceksin.',
 'Mevcut profille hedef profili karşılaştırıp iyileştirme adımlarını önceliklendireceksin.',
 'Seçili CIS kontrollerini varlık, erişim, kayıt ve kurtarma kanıtlarıyla değerlendireceksin.',
 'Bir iş hedefini BT kararlarına bağlayıp sorumluları ve başarı ölçütlerini belirleyeceksin.',
 'Bir bilgi varlığı için personele, fiziksel erişime ve teknolojiye ilişkin kontrolleri seçeceksin.'
]
function meetingButton(){
 return `<img src="/static/grc-akademi-v1/volkan-guler.jpg" alt=""><span><strong>${meetingLabel}</strong><small>Zoom üzerinden · 1 yıl boyunca sınırsız</small></span><svg class="calendar" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18M9 15l2 2 4-4"/></svg>`
}
function introduce(i){
 target=data.programs[i].lessons[0].id
 openWaitlist(i)
}
function home(page){
 const mine=page==='egitimlerim',all=data.programs
 const groups=['Denetim','Denetim','Teknoloji','Sınav hazırlığı','Sınav hazırlığı','Denetim','Teknoloji','Kariyer','Kariyer','Teknoloji','Teknoloji','Denetim','Denetim','Teknoloji','Denetim','Denetim','Teknoloji','Teknoloji','Denetim','Teknoloji','Standartlar','Standartlar','Standartlar','Standartlar']
 const order=[1,3,4,2,12,13,14,15,20,21,22,23,5,0,6,7,8,9,10,11,16,17,18,19]
 const first=saved.last!=null&&locate(saved.last)>=0&&!all[locate(saved.last)].lessons.find(l=>l.id===saved.last)?.locked?saved.last:4
 const banner='<section class="banner illustrated">'+scene('bootcamp','endüstriyel güvenlik laboratuvarında')+'<div class="scene-copy"><div class="eyeline"><i></i> VOLKAN GÜLER &nbsp; / &nbsp; CISA, CISM</div><h1>Sen öğrenmeye odaklan,<br><em>gerisini bana bırak.</em></h1><p class="hero-intro">Bootcamp’leri, sahada karşılaşacağın vakaları çözerek tecrübe kazanman için tasarladım.</p>'+heroPoints()+'<div class="buttons"><button class="btn" id="all">'+(data.access?'Derse devam et'+ic('arrow'):passLabel())+'</button><button class="ghost" id="start">'+ic('book')+(data.access?'Eğitimlerim':'İçeriği gör')+'</button></div></div></section>'
 const library=`<section class="illustrated panel member-art">${scene('egitimlerim','kütüphanede ders çalışıyor')}<div class="scene-copy"><div class="eyeline"><i></i> GRC USTASI</div><h1>Eğitimlerim</h1><button class="btn" id="resume-class">${saved.last!=null?'Kaldığım yerden devam et':'İlk derse başla'} ${ic('arrow')}</button></div></section>`
 const intro=mine?library:banner
 const title=mine?'Programlarım':filter==='Tümü'?'Bootcamp’ler':'Eğitimler'
 app.innerHTML=intro+'<div class="heading"><h2>'+title+'</h2><div id="filters"></div></div><div class="cards"></div><p class="foot">Ders sayıları müfredatın hedef kapsamını gösterir. CISA ve CISM sınavlarına yönelik bağımsız hazırlık eğitimleridir. Tamamlama belgesi ISACA sertifikası yerine geçmez.</p>'
 if(!mine&&data.mode==='demo'){
  const note=document.createElement('small')
  note.className='local-note';note.textContent='Yerel önizleme'
  $('#app .foot').before(note)
 }
 if(mine&&data.profile.until) $('.member-art .scene-copy').insertAdjacentHTML('beforeend','<p>Erişim bitişi · '+expiry()+'</p>')
 if(mine)$('#resume-class').onclick=()=>go(first)
 if($('#start')){
  const author=$('.banner .eyeline'),intro=document.createElement('div')
  intro.className='hero-byline'
  author.before(intro)
  intro.append(author,$('.academy-end .grc-social').cloneNode(true))
  $('#start').onclick=()=>{
   if(data.access){location.hash='egitimlerim';return}
   const section=$('#app .heading')
   section.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'})
   section.querySelector('h2').tabIndex=-1;section.querySelector('h2').focus({preventScroll:true})
  }
  $('#all').onclick=()=>data.access?go(first):pay(4)
 }
 for(const g of ['Tümü',...new Set(groups)]){
  const b=document.createElement('button');b.textContent=g;b.className=g===filter?'chosen':'';b.setAttribute('aria-pressed',g===filter)
  b.onclick=()=>{const pos=scrollY;filter=g;home(page);window.scrollTo(0,pos);$('#filters .chosen').focus({preventScroll:true});$('#filters .chosen').scrollIntoView({block:'nearest',inline:'nearest'})}
  $('#filters').append(b)
 }
 let grid=$('.cards'),split=false
 for(const i of order){
  const p=all[i]
  if(filter!=='Tümü'&&filter!==groups[i]&&!(filter==='Standartlar'&&i===5))continue
  if(!mine&&!p.bootcamp&&!split&&filter==='Tümü'){
   split=true
   grid.insertAdjacentHTML('afterend','<div class="heading"><h2>Tamamlayıcı eğitimler</h2></div><div class="cards more"></div>')
   grid=$('.more')
  }
  const a=document.createElement('article'),count=progress(p)
  {
   const sub=({1:'Yönetişim, risk ve uyum',3:'BT denetimi',4:'Bilgi güvenliği yönetimi',2:'Endüstriyel sistemler',12:'Model riski',13:'Olay yönetimi',14:'Operasyonel dayanıklılık',15:'Veri koruma'})[i]||groups[i]
   a.innerHTML='<a href="#ders/'+(saved.recent[i]??p.lessons[0].id)+'"><div class="poster"><img src="/static/grc-akademi-v1/b'+i+'.jpg" width="800" height="450" alt="" decoding="async" loading="'+([1,3,4,2].includes(i)?'eager':'lazy')+'"></div><div class="details"><span class="course-topic">'+sub+'</span><h3>'+p.name+'</h3><p>'+p.desc+'</p><div class="bottom">'+ic('book')+(data.access?p.lessons.length+' ders · '+count+' tamamlandı':lessonSummary(p))+ic('arrow')+'</div></div></a>'
  }
  if(p.bootcamp){
   const heading=a.querySelector('h3')
   heading.textContent=p.name
   const year=document.createElement('span')
   year.className='bootcamp-year'
   year.textContent='('+bootcampEdition+')'
   heading.append(' ',year)
   const current=document.createElement('span')
   current.className='bootcamp-current'
   current.innerHTML=ic('done')+'Güncel'
   a.querySelector('.bottom').before(current)
  }
  if(!data.access){
   const launch=a.querySelector('a')
   launch.href='#bekleme/'+i
   launch.setAttribute('aria-haspopup','dialog')
   launch.onclick=e=>{
    if(e.ctrlKey||e.metaKey||e.altKey||e.shiftKey)return
    e.preventDefault();introduce(i)
   }
  }
  grid.append(a)
 }
 if(filter==='Tümü')certificateSection()
 if(!grid.children.length)grid.innerHTML='<p class="empty">Henüz bu bölümde dersin yok. <a href="#programlar">Programları keşfet →</a></p>'
}
function lesson(id){
 const i=locate(id),p=data.programs[i],j=p.lessons.findIndex(a=>a.id===id),original=p.lessons[j],total=p.lessons.length,count=progress(p)
 const preview=!!original.locked
 const l=preview?practice(original,i,j):original
 const media=preview?'/static/grc-akademi-v1/preview/'+(id>=1000?p.lessons[0].id:id):'/lesson/'+id
 target=id
 document.title=l.title+' · '+p.name+' | GRC Ustası'
 setKilitContext(p.name+' · '+l.title)
 if(!preview){saved.last=id;saved.recent[i]=id;store()}
 app.innerHTML='<div class="crumb"><a href="#programlar">'+(p.bootcamp?'Bootcamp’ler':'Tamamlayıcı eğitimler')+'</a> <span>›</span> '+p.name+' <span>›</span> Ders '+num(j+1)+'</div><div class="workspace"><aside><section class="panel syllabus"><div class="inner"><div class="kicker">'+(preview?'DERS ÖNİZLEMELERİ':'DERS AKIŞI')+'</div><h2>'+p.name+'</h2>'+(preview?'<div class="program-scope">'+lessonSummary(p)+'</div>':'<div class="sumtime">Toplam video süresi <b>'+lengthText(p.duration)+'</b></div><div class="meter"><i style="width:'+Math.round(count*100/total)+'%"></i></div><div class="stats"><span>'+count+' / '+total+' ders tamamlandı</span><b>%'+Math.round(count*100/total)+'</b></div>')+'</div>'+
 p.lessons.map((a,k)=>'<button class="row '+(j===k?'current':'')+'" data-id="'+a.id+'"><span>'+num(k+1)+'</span><b>'+a.title+'</b><time>'+(preview?'15 sn':clock(a.duration))+'</time>'+ic(a.locked?'play':saved.done.includes(a.id)?'done':'play')+'</button>').join('')+'</section>'+
 '<section class="panel terminal"><div class="terminalTitle">'+ic('code')+' Komut alanı <small>Simülasyon</small><button id="expand" title="Komut alanını büyüt" aria-label="Komut alanını büyüt">⤢</button></div><div class="out" role="log">Kanıtı incelemek için “kanıt” yaz.</div><form><span>›</span><input id="command" autocomplete="off" placeholder="Komut gir..." aria-label="Komut gir" maxlength="300"><button aria-label="Gönder">'+ic('arrow')+'</button></form><div class="quick"><button>yardım</button><button>kanıt</button><button>ipucu</button><button>temizle</button></div></section>'+
 '<a class="panel download" '+(preview?'target="_blank" rel="noopener"':'download')+' href="'+media+'.pdf">'+ic('pdf')+'<span>'+(preview?'Örnek PDF’yi aç<small>Çalışma föyü · 1 sayfa</small>':'Ders PDF’ini indir<small>Çalışma föyü ve örnek çözüm</small>')+'</span>'+ic('dl')+'</a></aside>'+
 '<article class="viewer"><video controls playsinline preload="metadata" poster="/static/grc-akademi-v1/b'+i+'.jpg" src="'+media+'.mp4" aria-label="'+l.title+'"></video><div class="name"><div><div class="kicker">'+(preview?'DERS ÖNİZLEMESİ · 15 SN':'DERS '+num(j+1)+'  /  '+num(total)+' &nbsp; · &nbsp; '+(l.custom?'VİDEO DERS':'SESSİZ VAKA')+' · '+clock(l.duration))+'</div><h1>'+l.title+'</h1></div><button class="btn" id="next">'+(j===total-1?'Programlara dön':preview?'Sonraki önizleme':'Sonraki ders')+ic('arrow')+'</button></div>'+
 '<div class="tabs"><button>Vaka</button><button>Soru çöz</button><button>Notlarım</button>'+((data.access)?'<button class="review">Birebir geri bildirim</button>':'')+'</div><div id="body"></div><div id="finish"></div></article></div>'
 if(p.source){
  const link=document.createElement('a')
  link.href=p.source;link.target='_blank';link.rel='noopener noreferrer';link.className='course-ref'
  link.textContent=p.name+' · Resmî kaynak ↗'
  $('.workspace aside').append(link)
 }
 const plan=document.createElement('button')
 plan.className='plan-call'
 plan.innerHTML=meetingButton()
 plan.onclick=()=>meeting(id)
 $('.workspace .name').after(plan)
 const video=$('.viewer video')
 watchMedia(video)
 let engaged=false
 const ask=document.createElement('button')
 ask.className='ask-kilit'
 ask.innerHTML='<img src="/static/grc-akademi-v1/ai-kilit.png" alt="">Kilit Kafa’ya sor <small>AI</small>'
 ask.onclick=()=>{engaged=true;openKilit()}
 $('.tabs').append(ask)
 if(preview){
  const strip=document.createElement('section')
  strip.className='trial-strip'
  strip.innerHTML='<div><b>Ders önizlemesi</b><span>15 sn video · Örnek soru ve ders PDF’i</span></div><button class="btn">'+ic('lock')+offerTitle()+'</button>'
  $('.workspace').before(strip)
  strip.querySelector('button').onclick=()=>{video.pause();pay(id)}
  $('.workspace').addEventListener('pointerdown',e=>{if(e.target!==video)engaged=true})
  $('.workspace').addEventListener('focusin',e=>{if(e.target!==video)engaged=true})
  video.onended=()=>{if(video.isConnected&&!engaged&&!dialog.open&&!kilitOpened())pay(id)}
 }else{
  video.onloadedmetadata=()=>{if(saved.time[id]&&saved.time[id]<video.duration-1)video.currentTime=saved.time[id]}
  video.ontimeupdate=()=>{saved.time[id]=Math.floor(video.currentTime);store()}
  video.onended=()=>{if(video.isConnected&&!$('.review.active'))tab(l.q?1:0)}
 }
 document.querySelectorAll('.row').forEach(b=>b.onclick=()=>go(+b.dataset.id))
 $('#next').onclick=()=>j<total-1?go(p.lessons[j+1].id):location.hash='programlar'
 async function completeLesson(answer){
  if(saved.done.includes(id))return true
  try{
   await request('/progress',{lesson:id,answer})
   if(!saved.done.includes(id))saved.done.push(id)
   store()
   if(!document.body.contains(video))return false
   const n=progress(p)
   $('.meter i').style.width=Math.round(n*100/total)+'%'
   $('.stats span').textContent=n+' / '+total+' ders tamamlandı'
   $('.stats b').textContent='%'+Math.round(n*100/total)
   $('.row.current svg').outerHTML=ic('done')
   if(n===total)awardButton(i,$('#finish'))
   return true
  }catch(err){if(document.body.contains(video))$('#finish').textContent=err.message;return false}
 }
 async function answer(a,notify=true){
  const correct=a===l.answer,feedbackEl=$('#feedback')
  if(correct&&!preview&&!await completeLesson(a))return
  if(!feedbackEl.isConnected)return
  feedbackEl.textContent=correct?'Doğru. '+l.why:'Tekrar dene. Kanıtın hangi iddiayı doğrudan desteklediğine bak.'
  feedbackEl.className=correct?'right':'wrong'
  if(notify)kilitReact(correct?'kutla':'incele',correct?'Tebrikler! Doğru cevabı buldun.':'Kanıta bir daha bakalım mı?')
  if(preview&&!correct)$('#finish').replaceChildren()
  if(preview&&correct){
   $('#finish').innerHTML='<button class="ghost">Tam derse eriş '+ic('arrow')+'</button>'
   $('#finish button').onclick=()=>{video.pause();pay(id)}
  }
 }
 if(count===total)awardButton(i,$('#finish'))
 const tabs=[...document.querySelectorAll('.tabs button:not(.ask-kilit)')]
 if(!l.q){tabs[0].textContent='Ders özeti';tabs[1].hidden=true}
 function tab(k){
 tabs.forEach((b,n)=>b.classList.toggle('active',n===k))
 let body=$('#body')
 if(preview)$('#finish').replaceChildren()
 if(k===3){feedback(body,l,video);return}
 if(!l.q&&k<2){body.innerHTML='<p>'+l.scenario+'</p><button class="ghost">'+(saved.done.includes(id)?'✓ Tamamlandı':'Dersi tamamla')+'</button>';body.querySelector('button').onclick=async()=>{if(!saved.done.includes(id)&&await completeLesson())lesson(id)};return}
 if(k===0){body.innerHTML='<p>'+l.scenario+'</p><b>İncelenecek kanıt</b><p>'+l.evidence+'</p><button class="ghost">Uygulamayı çöz →</button>';body.querySelector('button').onclick=()=>tab(1)}
 if(k===1){body.innerHTML='<p>'+l.evidence+'</p><b>'+l.q+'</b>'+l.choices.map((a,n)=>'<button class="choice">'+(n?'B':'A')+' · '+a+'</button>').join('')+'<p id="feedback" class="right"></p>';body.querySelectorAll('button').forEach((b,n)=>b.onclick=()=>answer(l.choices[n]));if(saved.done.includes(id))answer(l.answer,false)}
 if(k===2){body.innerHTML='<textarea placeholder="Ders notlarını buraya yaz..."></textarea><small>Notların bu tarayıcıda saklanır.</small>';let ta=body.querySelector('textarea');ta.value=localStorage[scope+'note'+id]||'';ta.oninput=()=>localStorage[scope+'note'+id]=ta.value}
 }
 tabs.forEach((b,n)=>b.onclick=()=>{tab(n);if(n===2)kilitReact('oku','Aklına takılanları not alabilirsin.');if(n===1)kilitReact('incele','Önce kanıta bakalım.')});tab(location.hash.endsWith('/geribildirim')&&tabs[3]?3:preview?1:0)
 if(!l.hasPdf)$('.download').remove()
 const cmd=$('#command'),expand=$('#expand')
 let history=[],index=0
 function widen(flag){
 $('.workspace').classList.toggle('wide',flag);expand.textContent=flag?'⤡':'⤢'
 expand.title=flag?'Komut alanını küçült':'Komut alanını büyüt';expand.setAttribute('aria-label',expand.title)
 expand.setAttribute('aria-pressed',flag);localStorage.kkWide=flag?'1':'0'
 }
 widen(localStorage.kkWide==='1');expand.onclick=()=>{widen(!$('.workspace').classList.contains('wide'));cmd.focus({preventScroll:true})}
 cmd.onkeydown=e=>{if(e.key==='Escape')widen(false);if(['ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();index=Math.max(0,Math.min(history.length,index+(e.key==='ArrowUp'?-1:1)));cmd.value=history[index]||''}}
 if(!l.q){$('.out').textContent='Ders açıklaması için “vaka” yaz.';$('.quick button:nth-child(2)').textContent='vaka';$('.quick button:nth-child(3)').hidden=true}
 function command(value){
 if(!value.trim())return
 history.push(value);index=history.length
 let k=value.trim().toLocaleLowerCase('tr').replaceAll('ı','i'),out=$('.out')
 if(k==='temizle'){out.textContent='';return}
 const commands=!l.q?{yardim:'vaka · temizle',vaka:l.scenario||l.title}:{yardim:'vaka · kanıt · soru · ipucu · cevap a · cevap b · temizle',vaka:l.scenario,kanit:l.evidence,soru:l.q+' A) '+l.choices[0]+' B) '+l.choices[1],ipucu:l.why.split('.')[0]+'.'}
 if(k==='kanit'||k==='ipucu')kilitReact('incele',k==='kanit'?'Kanıtı bulduk! Hangi sonucu destekliyor?':'İpucunu kanıtla karşılaştır.')
 let text=Object.hasOwn(commands,k)?commands[k]:'Komut bulunamadı. “yardım” yaz.'
 if(l.q&&/^cevap [ab]$/.test(k)){tab(1);answer(l.choices[k.endsWith('a')?0:1]);text=$('#feedback').textContent}
 out.textContent+='\n› '+value+'\n'+text;out.scrollTop=out.scrollHeight
 }
 $('.terminal form').onsubmit=e=>{e.preventDefault();command($('#command').value);$('#command').value=''}
 document.querySelectorAll('.quick button').forEach(b=>b.onclick=()=>command(b.textContent))
}
function route(){
 setKilitContext('')
 filter='Tümü'
 let path=location.hash.slice(1),m=path.match(/^ders\/(\d{1,8})(?:\/geribildirim)?$/)
 if(path==='giris'){location.assign($('#account').href);return}
 if(m&&locate(+m[1])<0){path='programlar';m=null;history.replaceState(null,'','/#programlar')}
 const waitPath=path.match(/^bekleme\/(\d{1,3})$/)
 if(waitPath&&data.programs[+waitPath[1]]){
  history.replaceState(null,'','/#bootcampler')
  route();introduce(+waitPath[1]);return
 }
 if(m&&!data.access){
  const program=locate(+m[1])
  history.replaceState(null,'','/#bootcampler')
  route();introduce(program);return
 }
 if(path.startsWith('dogrula/')){document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('here',a.hash==='#sertifika'));verifyAward(path.slice(8));return}
 const memberOnly=path==='sinav'||path==='egitimlerim'
 if(!data.access&&memberOnly){
  const id=4
  history.replaceState(null,'','/#programlar')
  route(); pay(id);return
 }
 let tab=m?(data.access?'egitimlerim':'programlar'):['programlar','bootcampler','yollar','egitimlerim','sinav','sertifika','kurumsal','ben-kimim'].includes(path)?path:'programlar'
 if(!m&&path!==tab&&!['erisim','basvuru'].includes(path))history.replaceState(null,'',location.pathname+location.search+'#programlar')
 document.querySelectorAll('nav a').forEach(a=>{
  const active=a.hash==='#'+(tab==='programlar'?'bootcampler':tab)
  a.classList.toggle('here',active)
  if(active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')
 })
 document.title='GRC Ustası | '+$('nav .here').textContent
 const join=['programlar','bootcampler','kurumsal'].includes(tab)
 const headerAction=$('#access')
 headerAction.hidden=!!data.access
 headerAction.innerHTML=join?'Bekleme listesi '+ic('arrow'):data.amount==null?'Tümüne eriş':'Tümüne eriş <span>'+price()+'</span>'
 headerAction.setAttribute('aria-haspopup','dialog')
 headerAction.onclick=()=>{navOpen(false);if(join)openWaitlist();else pay(target)}
 if(path==='kurumsal')corporate()
 else if(path==='ben-kimim')instructor()
 else if(path==='sertifika')certificatePage()
 else if(path==='yollar')paths()
 else if(path==='sinav')exam(3)
 else if(m&&locate(+m[1])>=0)lesson(+m[1])
 else home(tab)
 if(path==='erisim'&&!data.access)pay(4);if(path==='basvuru')account()
 window.scrollTo(0,0)
}
async function load(){
 const r=await fetch('/akademi-vitrin/katalog/')
 if(!r.ok)throw Error('Eğitimler yüklenemedi.')
 data=await r.json()
 scope='grc:'+ (data.profile?.id||'guest')+':'
 try{saved=JSON.parse(localStorage[scope+'progress']||'null')}catch{saved=null}
 saved??={done:[],recent:{},time:{}}
 saved.done=data.done||[]

 $('#application-account').hidden=!data.profile
 $('#application-account').onclick=account
 $('#end-year').textContent=new Date().getFullYear()
 $('#end-kilit').onclick=()=>openKilit()
 $('#end-wait').onclick=()=>openWaitlist()
 $('nav a[href="#bootcampler"]').onclick=e=>{
  if(!['#programlar','#bootcampler'].includes(location.hash)||e.ctrlKey||e.metaKey||e.altKey||e.shiftKey)return
  e.preventDefault()
  if(filter!=='Tümü')route()
  $('#end-top').click()
 }
 $('#end-wait').hidden=data.access
 $('#end-top').onclick=()=>{
  $('header .logo').focus({preventScroll:true})
  window.scrollTo({top:0,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
 }
 document.querySelectorAll('.academy-end a[href^="#"]').forEach(a=>a.onclick=()=>{
  if(a.hash===location.hash){
   if(a.hash==='#bootcampler'&&filter!=='Tümü')route()
   $('#end-top').click()
  }
 })
 document.querySelectorAll('[data-member]').forEach(a=>a.hidden=!data.access)
 document.body.classList.toggle('member',data.access)
}
setupEntryMotion()
load().then(()=>{
 if(data.aiEnabled) setupKilit()
 else {
  openKilit=setKilitContext=kilitReact=kilitOpened=()=>false
  const style=document.createElement('style')
  style.textContent='.ask-kilit,#end-kilit,#kilit,.ai-offer{display:none!important}'
  document.head.append(style)
 }
 if(!data.popup)offerWaitlist()
 window.onhashchange=()=>{dialog.close();route();revealRoute()}
 route()
 revealRoute()
 if(location.search){
  const q=new URLSearchParams(location.search)
  if(q.has('iptal')||q.has('bekle')){
   app.insertAdjacentHTML('afterbegin','<p class="state" role="status">'+(q.has('iptal')?'Ödeme iptal edildi.':'Ödeme doğrulanıyor. Lütfen tekrar ödeme yapma.')+'</p>')
   history.replaceState(null,'','/')
  }
 }
}).catch(()=>{hideLoader();app.removeAttribute('aria-busy');app.innerHTML='<p class="loading">Eğitimler yüklenemedi. <a href="/">Yeniden dene</a></p>'})
const pathsList=[
 ['BT denetçiliğine giriş','Denetim',0,[0,1,3,7],'İlk denetim dosyanı hazırla. Yetki kayıtlarını incele, bulgunu yaz ve mülakatta anlat.'],
 ['Bilgi güvenliği yönetimi','Yönetim',4,[1,5,4],'Bir yönetim toplantısına hazırlan. Hangi güvenlik yatırımına öncelik verirdin?'],
 ['Endüstriyel sistemler','Teknoloji',2,[0,2,5],'Bir üretim hattını izle. Sensörden bakım ekibine kadar kesinti yaratabilecek bağımlılıkları bul.'],
 ['Denetimde otomasyon','Teknoloji',6,[0,10,6],'Binlerce kaydı karşılaştır. Yapay zekânın işaretlediği istisnalardan hangileri gerçekten bulgu?'],
 ['Uluslararası kariyer','Kariyer',8,[8,7,3],'İngilizce kanıt iste, bir denetim görüşmesi yürüt ve çalışmanı yabancı bir işverene sun.'],
 ['Bulut ve tedarikçi riski','Yönetim',9,[1,9,11],'Bulut hizmeti kesildiğinde kimin devreye gireceğini sözleşme ve erişim kayıtlarından çıkar.'],
 ['Yapay zekâ ve mahremiyet','Teknoloji',12,[15,12,6],'Bir modelin kullandığı verileri izle. Hangi kararlar için insan onayı gerektiğini belirle.'],
 ['Olaydan kurtarmaya','Teknoloji',13,[17,13,14],'İlk alarmdan hizmetin geri dönüşüne kadar yaşananları kayıtlarla yeniden kur.'],
 ['Teknik kontrol ve raporlama','Denetim',18,[16,19,18],'Açık kalan bir hesabı ve geciken bir yamayı incele. İkisini de yönetimin anlayacağı bir dille raporla.'],
 ['Standartlar ve çerçeveler','Denetim',22,[20,21,22,5,23],'Tek bir kurumun güvenlik hedeflerini farklı çerçevelerle değerlendir ve bir iyileştirme planı çıkar.']
]
function paths(){
 app.innerHTML=`<section class="illustrated panel path-art">${scene('yollar','İstanbul Boğazı manzarasında haritayla yol seçiyor')}
  <div class="scene-copy"><div class="eyeline"><i></i> KİLİT KAFA İLE</div>
  <h1>Öğrenme <em>yolları</em></h1>
  <p>Bir hedef seç, Kilit Kafa sana nereden başlayacağını göstersin. Her adımda yeni bir saha problemi çöz.</p>
  <button class="ghost pick-path">${mascot('travel')} Bana bir yol öner ${ic('arrow')}</button>
  </div></section>
  <div class="path-choices" role="group" aria-label="Hedefe göre öğrenme yolları"></div>
  <div id="tracks" class="journeys"></div>`
 const grid=$('#tracks'),choices=$('.path-choices')
 const art=['#ffcb6e','#76e7c6','#8ecaff','#c1adff','#84dede']
 const pick=$('.pick-path')
 function renderPaths(category,focus=-1){
  grid.replaceChildren()
  for(const b of choices.children)b.setAttribute('aria-pressed',String(b.dataset.category===category))
  pathsList.forEach(([title,group,image,order,goal],idx)=>{
   if(focus!==-1?idx!==focus:category!=='Tümü'&&group!==category)return
   const block=document.createElement('section')
   block.className='path-card'
   block.style.setProperty('--route-color',art[idx%art.length])
   block.innerHTML=`<div class="journey-top">
     <img src="/static/grc-akademi-v1/b${image}.jpg" loading="${idx<2||focus>=0?'eager':'lazy'}" width="800" height="450" alt="">
     <div class="journey-heading"><div class="route-type"><svg width="21" height="18" viewBox="0 0 24 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="4" cy="15" r="2.7"/><circle cx="20" cy="5" r="2.7"/><path d="M7 15h5a2.5 2.5 0 0 0 0-5H8a2.5 2.5 0 0 1 0-5h9"/></svg>YOL ${num(idx+1)} · ${order.length} ADIM</div><h2>${title}</h2></div>
    </div><div class="journey-body"><p>${goal}</p><ol></ol></div>`
   const steps=block.querySelector('ol')
   order.forEach((i,n)=>{
    const prog=data.programs[i],li=document.createElement('li')
    const link=document.createElement('a')
    link.href=data.access?'#ders/'+(saved.recent[i]??prog.lessons[0].id):'#bekleme/'+i
    const sub=data.access?progress(prog)+'/'+prog.lessons.length+' · '+lengthText(prog.duration):lessonSummary(prog)
    link.innerHTML=`<span class="waypoint">${num(n+1)}</span><div><b>${programTitle(prog)}</b><small>${sub}</small></div>${ic('arrow')}`
    if(!data.access){
     link.setAttribute('aria-haspopup','dialog')
     link.onclick=e=>{
      if(e.ctrlKey||e.metaKey||e.altKey||e.shiftKey)return
      e.preventDefault();introduce(i)
     }
    }
    li.append(link);steps.append(li)
   })
   grid.append(block)
  })
 }
 for(const name of ['Tümü','Denetim','Yönetim','Teknoloji','Kariyer']){
  const button=document.createElement('button')
  button.textContent=name;button.dataset.category=name
  button.onclick=()=>renderPaths(name)
  choices.append(button)
 }
 pick.onclick=()=>{
  const goals=[
   ['Denetim yapacağım','İlk denetimimi planlamak','Teknik bulguları raporlamak','Standartları eşleştirmek'],
   ['Yönetim ve kariyer','Güvenlik programını yönetmek','Uluslararası bir pozisyona hazırlanmak','Bulut ve tedarikçi riskini yönetmek'],
   ['Teknoloji ve operasyon','Üretim hattını denetlemek','Veri analizini otomatikleştirmek','Yapay zekâ kullanımını değerlendirmek','Olayları inceleyip hizmeti geri kazanmak']
  ]
  const matches=[[0,8,9],[1,4,5],[2,3,6,7]]
  function choose(group){
   const labels=group==null?goals.map(g=>g[0]):goals[group].slice(1)
   show(group==null?'Hangi alana odaklanmak istiyorsun?':'İlk hedefin ne?',`<section class="path-picker">${mascot(group==null?'inspect':'study')}<p>Kilit Kafa ile yolunu seç · ${group==null?1:2}/2</p><div></div></section>`)
   labels.forEach((name,n)=>{
    const btn=document.createElement('button')
    btn.innerHTML=name+ic('arrow')
    btn.onclick=()=>{
     if(group==null)return choose(n)
     dialog.close()
     renderPaths(null,matches[group][n])
     pick.innerHTML=mascot('cheer')+'Başka bir yol seç '+ic('arrow')
     choices.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'})
     const h=grid.querySelector('h2')
     h.tabIndex=-1;h.focus({preventScroll:true})
    }
    $('.path-picker>div').append(btn)
   })
  }
  choose(null)
 }
 renderPaths('Tümü')
}
function exam(i){
 const p=data.programs[i],list=p.lessons.filter(l=>!l.locked&&l.q)
 app.innerHTML='<section class="illustrated panel member-art">'+scene('sinav','bir vaka sorusunu inceliyor')+'<div class="scene-copy"><div class="eyeline"><i></i> GRC USTASI</div><h1>Soru bankası</h1><div id="filters"><button>CISA</button><button>CISM</button></div></div></section><section class="panel test"><h2>'+p.name+' · Mini deneme</h2><p>Bootcamp vakalarından '+list.length+' özgün soru. Resmî sınav değildir.</p><div id="case"></div></section>'
 document.querySelectorAll('#filters button').forEach((b,k)=>{b.classList.toggle('chosen',i===k+3);b.onclick=()=>exam(k+3)})
 let answers=[]
 function run(n){
 let body=$('#case')
 if(n===list.length){
 body.innerHTML='<h2>'+answers.filter(Boolean).length+' / '+list.length+' doğru</h2>'+list.map((l,k)=>'<a class="doc" href="#ders/'+l.id+'">'+(answers[k]?'✓':'×')+' '+l.title+' →</a>').join('')+'<button class="btn">Tekrar çöz</button>'
 body.querySelector('button').onclick=()=>exam(i);localStorage[scope+'exam'+i]=JSON.stringify(answers);return}
 let l=list[n]
 body.innerHTML='<div class="kicker">SORU '+(n+1)+' / '+list.length+'</div><p>'+l.scenario+' '+l.evidence+'</p><b>'+l.q+'</b>'+l.choices.map(c=>'<button class="choice">'+c+'</button>').join('')+'<p id="result"></p><button class="btn" hidden>Devam et →</button>'
 body.querySelectorAll('.choice').forEach((b,k)=>b.onclick=()=>{let pass=l.choices[k]===l.answer;kilitReact(pass?'kutla':'incele',pass?'Harika! Bir soru daha çözelim mi?':'Gerekçeyi birlikte inceleyelim.');answers.push(pass);body.querySelectorAll('.choice').forEach(e=>e.disabled=true);$('#result').textContent=(pass?'Doğru. ':'Yanlış. Doğru seçenek: '+l.answer+'. ')+l.why;$('#result').className=pass?'right':'wrong';body.querySelector('.btn').hidden=false})
 body.querySelector('.btn').onclick=()=>run(n+1)
 }
 run(0)
}

async function feedback(body,lesson,video){
 video.pause()
 const url='/feedback?lesson='+lesson.id
 body.innerHTML='<section class="panel reviews"><h3>Birebir geri bildirim iste</h3><p>Çözümünü veya takıldığın noktayı yaz. Yanıtı bu dersin altında göreceksin.</p><textarea maxlength="2000" aria-label="Geri bildirim isteği" placeholder="Bu derste hazırladığım bulguyu değerlendirir misin?"></textarea><label><input class="include" type="checkbox" checked> Video konumunu ekle <b></b></label><button class="btn">'+'Talebi gönder'+'</button><small role="status"></small><div class="thread"></div></section>'
 const panel=body.querySelector('.reviews'),thread=panel.querySelector('.thread'),input=panel.querySelector('textarea'),status=panel.querySelector('small'),send=panel.querySelector('button')
 let time=Math.floor(video.currentTime)
 panel.querySelector('b').textContent=clock(time)

 function render(list){
 thread.replaceChildren()
 for(const q of list){
 const el=document.createElement('article')
 el.innerHTML='<b></b><p></p><strong></strong><p></p>'
 el.querySelector('b').textContent='Sen · '+new Date(q.created).toLocaleString('tr-TR')
 if(q.time!=null){
 const t=document.createElement('button');t.textContent='▶ '+clock(q.time);t.onclick=()=>{video.currentTime=q.time;video.scrollIntoView({block:'center',behavior:'smooth'});video.play().catch(()=>{})};el.append(t)}
 el.querySelector('p').textContent=q.message
 el.querySelector('strong').textContent=q.reply?'GRC Ustası · '+new Date(q.answered).toLocaleString('tr-TR'):'Yanıt bekleniyor'
 el.querySelector('p:last-of-type').textContent=q.reply||''
 thread.append(el)
 }
 }
 async function update(payload){
 const res=await fetch(url,payload?{method:'POST',body:JSON.stringify(payload)}:{})
 if(!res.ok)throw Error()
 render(await res.json())
 }
 send.disabled=true
 try{await update()}catch{status.textContent='Talepler yüklenemedi. Lütfen tekrar dene.'}finally{send.disabled=false}
 send.onclick=async()=>{
 if(!input.value.trim()){input.focus();status.textContent='Önce geri bildirim istediğin konuyu yaz.';return}
 send.disabled=true
 try{await update({message:input.value.trim(),time:panel.querySelector('.include').checked?time:null});input.value='';status.textContent=data.mode==='demo'?'Yerel yönetim paneline kaydedildi.':'Talebin gönderildi.'}
 catch{status.textContent='Gönderilemedi. Tekrar dene.'}finally{send.disabled=false}
 }
}
const menu=$('#menu')
function navOpen(flag){
 menu.setAttribute('aria-expanded',String(flag))
 $('nav').classList.toggle('open',flag)
}
menu.onclick=()=>navOpen(menu.getAttribute('aria-expanded')!=='true')
matchMedia('(max-width:899px)').addEventListener('change',()=>navOpen(false))
document.addEventListener('click',e=>{if(!menu.contains(e.target))navOpen(false)})
document.addEventListener('keydown',e=>{if(e.key==='Escape')navOpen(false)})

function viewAward(record){
 const check=record?location.origin+'/#dogrula/'+record.ref:''
 show(record?'Bitirme sertifikası':'Sertifika örneği',diploma(record)+(record?'<div class="buttons"><button class="btn" id="print-award">Yazdır / PDF kaydet</button><a href="'+check+'" target="_blank" rel="noopener">Belgeyi doğrula ↗</a></div>':'')+'<p class="cert-note">GRC Ustası eğitim belgesidir. ISACA veya akredite bir ISO sertifikası yerine geçmez.</p>')
 dialog.classList.add('award-dialog')
 const recipient=$('.award-dialog .recipient')
 recipient.textContent=record?.fullName||'Ad Soyad'
 if(recipient.textContent.length>26)recipient.classList.add('long')
 if(recipient.textContent.length>45)recipient.classList.add('longer')
 if(record)$('#print-award').onclick=()=>{
  const paper=$('.award-dialog .paper-wrap').cloneNode(true)
  const link=document.createElement('div')
  link.className='verify-url';link.textContent=check;paper.append(link)
  paper.id='cert';document.body.append(paper);dialog.close()
  const cleanup=()=>{paper.remove();if(!dialog.open)viewAward(record)}
  window.addEventListener('afterprint',cleanup,{once:true})
  window.print()
 }
}
function awardButton(i,where){
 if(!data.programs[i]?.bootcamp)return
 const record=data.awards.find(a=>a.program===i)
 const title=data.programs[i].name
 where.innerHTML='<button class="ghost">'+ic('book')+title+' · '+(record?.ref?'Bitirme sertifikasını aç':record?'Sertifika onayı bekleniyor':'Bitirme sertifikası talep et')+'</button>'
 where.querySelector('button').onclick=()=>{
  if(record?.ref)return viewAward(record)
  if(record)return show('Başvurun incelemede','<p>Laboratuvar, vaka çalışmaları, final ve COE kredileri onaylandığında sertifikan burada açılacak.</p>')
  show('Bitirme sertifikası','<p>'+title+' derslerini tamamladın. Eğitmen laboratuvar ve vaka çalışmalarını, final sonucunu ve en az 30 COE kredisini kontrol edecek.</p><form id="auth"><label>Sertifikadaki adın ve soyadın<input autocomplete="name" required minlength="3" maxlength="70"></label><button class="btn">Onaya gönder</button></form>')
  $('#auth').onsubmit=e=>{
   e.preventDefault()
   const f=e.currentTarget
   busy(f.querySelector('button'),async()=>{
    const result=await request('/certificate',{program:i,fullName:f.elements[0].value})
    data.awards=result.awards
    dialog.close();awardButton(i,where)
   })
  }
 }
}
async function verifyAward(ref){
 document.title='GRC Ustası | Belge doğrulama'
 app.innerHTML='<p class="loading">'+mascot('orbit')+'Belge numarası kontrol ediliyor…</p>'
 try{
  const r=await fetch('/verify?ref='+encodeURIComponent(ref))
  if(!r.ok)throw Error()
  const x=await r.json()
  if(location.hash!=='#dogrula/'+ref)return
  app.innerHTML='<section class="panel check-doc"><div class="kicker">GRC USTASI · BELGE DOĞRULAMA</div><h1></h1><p></p><strong></strong></section>'
  $('.check-doc h1').textContent=x.sample?'Örnek sertifika · Yerel kayıt':'Sertifika doğrulandı'
  $('.check-doc p').textContent=x.title+' · '+x.fullName+' · '+new Date(x.issued).toLocaleDateString('tr-TR')
  $('.check-doc strong').textContent=x.ref
 }catch{if(location.hash==='#dogrula/'+ref)app.innerHTML='<p class="loading">Belge doğrulanamadı. Numarayı kontrol et.</p>'}
}

function certificateSection(featured=false){
  const all=data.programs
  const info=document.createElement('section')
  info.className='award-intro panel'
  info.innerHTML='<div><div class="kicker">GRC USTASI</div><h2>Bitirme sertifikası</h2><p>Sekiz bootcamp’in her biri için ayrı sertifika alabilirsin. Dersleri, laboratuvar ve vaka çalışmalarını tamamla, senaryo tabanlı finali geç ve en az 30 COE kredisi kazan.</p><button class="ghost" id="sample">Sertifika örneğini gör '+ic('arrow')+'</button></div>'+diploma(null)
  if(featured){
   info.className='illustrated panel cert-art'
   const copy=info.firstElementChild
   copy.className='scene-copy'
   copy.querySelector('h2').outerHTML='<h1>Bitirme <em>sertifikası</em></h1>'
   copy.querySelector('.kicker').outerHTML='<div class="eyeline"><i></i> GRC USTASI</div>'
   const paper=info.lastElementChild
   const sample=document.createElement('button')
   sample.type='button'
   sample.className='cert-mini'
   sample.setAttribute('aria-label','Örnek sertifikayı büyüt')
   sample.append(paper)
   sample.onclick=()=>viewAward(null)
   $('.lookup').prepend(sample)
   info.insertAdjacentHTML('afterbegin',scene('sertifika','mezuniyeti kutluyor'))
  }
  $('.foot').before(info)
  $('#sample').onclick=()=>viewAward(null)
  if(data.access){
   for(const i of all.keys()){
    if(progress(all[i])!==all[i].lessons.length&&!data.awards.some(a=>a.program===i))continue
    const el=document.createElement('div')
    el.className='award-link'
    info.before(el);awardButton(i,el)
   }
  }
}
function certificatePage(){
 app.innerHTML=`<div class="cert-page">
  <div class="foot">GRC Ustası program tamamlama belgesidir. ISACA’nın CISA veya CISM unvanlarını ya da akredite ISO sertifikasını vermez.</div>
  <section class="lookup panel">
   <div><h2>Sertifika doğrula</h2><p>Belge numarasını sağ üst köşede bulabilirsin.</p></div>
   <form id="lookup"><input aria-label="Sertifika numarası" placeholder="GRC-2026-…" maxlength="45" required><button class="btn">Doğrula ${ic('arrow')}</button></form>
  </section>
 </div>`
 certificateSection(true)
 $('#lookup').onsubmit=e=>{
  e.preventDefault()
  const ref=e.currentTarget.elements[0].value.trim().toUpperCase()
  if(ref)location.hash='dogrula/'+encodeURIComponent(ref)
 }
}
function instructor(){
 app.innerHTML=`<section class="bio panel">
  <div class="profile-photo"><img src="/static/grc-akademi-v1/sekmeler/profil.jpg" alt="Volkan Güler ve Kilit Kafa" fetchpriority="high"></div>
  <div class="bio-content">
   <div class="eyeline"><i></i> GRC USTASI EĞİTMENİ</div>
   <h1>Volkan <em>Güler</em></h1>
   <p class="bio-role">BT denetimi, siber güvenlik ve teknoloji riski</p>
   <div class="bio-badges">
    <div><img src="/static/grc-akademi-v1/cisa.png" width="60" height="60" alt=""><span><b>CISA</b><small>Certified Information<br> Systems Auditor</small></span></div>
    <div><img src="/static/grc-akademi-v1/cism.png" width="60" height="60" alt=""><span><b>CISM</b><small>Certified Information<br> Security Manager</small></span></div>
   </div>
   <p>Bir denetimde “Erişimler kontrol ediliyor mu?” diye sorduğumda, cevabı sistem kayıtlarında ararım. Bootcamp’lerde de birlikte bir vakayı ele alır, kanıtı inceler ve bulgunun iş için ne anlama geldiğini yazarız.</p>
   <div class="buttons"><a class="btn" href="#bootcampler">Bootcamp’leri incele ${ic('arrow')}</a><a class="ghost" target="_blank" rel="noopener noreferrer" href="${$('.academy-end .grc-social a').href}">${ic('play')} YouTube’da izle</a></div>
  </div>
 </section>
 <div class="career-stats">
  <div><strong>350+</strong><span>Denetim</span></div>
  <div><strong>100+</strong><span>Saha çalışması yaptığım kurum</span></div>
  <div><strong>135+</strong><span>Gelişimine katkı sağladığım profesyonel</span></div>
 </div>
 <section class="journey">
  <div>
   <div class="portrait-line"><img src="/static/grc-akademi-v1/volkan-guler.jpg" alt="Volkan Güler" width="64" height="64"><div class="eyeline"><i></i> EĞİTİM VE KARİYER</div></div>
   <h2>Denetim yolculuğum</h2>
   <div class="focus-list" aria-label="Uzmanlık alanlarım">
    <span>GRC</span><span>BT denetimi</span><span>ISO 27001</span><span>Teknoloji riski</span><span>Siber güvenlik</span><span>Bulut güvenliği</span><span>Kimlik ve erişim yönetimi (IAM)</span>
   </div>
  </div>
  <div class="bio-story">
   <p>Türkiye’de doğup büyüdüm. Bilkent ve Sabancı üniversitelerinde eğitim aldım. Ardından Belçika’da, KU Leuven’de Prof. Bart Preneel ile siber güvenlik alanında akademik çalışmalar yürüttüm.</p>
   <p>Türkiye’de iki büyük bankada BT denetimi yaptım. Avrupa’da özel bankalarda ekip yönettim. Belçika, Çekya, Bulgaristan, ABD ve Birleşik Krallık’tan meslektaşlarımın gelişimine katkı sağladım.</p>
   <p>New York Finans Bölgesi’nde, Hong Kong’da ve Singapur’da teknoloji ve siber güvenlik denetimleri yaptım.</p>
  </div>
 </section>
 <section class="work-history">
  <div class="eyeline"><i></i> PROFESYONEL DENEYİM</div>
  <h2>Çalıştığım kurumlar ve sektörler</h2>
  <ol>
   <li><small>Türkiye</small><h3>QNB Finansbank</h3><p>Bankacılıkta teknoloji risklerini ve bu risklere karşı kurulan BT kontrollerini inceledim.</p></li>
   <li><small>Türkiye</small><h3>Garanti BBVA</h3><p>Büyük ölçekli bankacılık süreçlerinde kurumsal kontrollerin işleyişini denetledim.</p></li>
   <li><small>Türkiye</small><h3>Savunma sanayii</h3><p>Ankara’da savunma sanayii şirketlerinde denetim yaptım. Gizlilik gereği şirket adlarını paylaşmıyorum.</p></li>
   <li><small>Belçika</small><h3>Credendo</h3><p>Finans sektöründe teknoloji kontrollerini ve riskleri farklı düzenlemeler açısından değerlendirdim.</p></li>
   <li><small>Belçika</small><h3>KBC</h3><p>Uluslararası bankacılıkta BT denetimi, siber güvenlik ve teknoloji riski üzerine çalıştım.</p></li>
  </ol>
  <p class="affiliation">Bu kurumları mesleki geçmişimi anlatmak için paylaşıyorum. İsimlerinin burada geçmesi, GRC Ustası’nın müşterisi, sponsoru veya iş ortağı oldukları ya da programı onayladıkları anlamına gelmez.</p>
 </section>
 <section class="field-work">
  <div><div class="eyeline"><i></i> BAĞIMSIZ ÇALIŞMALARIM</div><h2>Sahada denetim</h2></div>
  <article><h3>Türkiye’de üretim ve KOBİ’ler</h3><p>İzmir, Manisa ve Kahramanmaraş’taki organize sanayi bölgelerinde KOBİ’lerin kullandığı teknolojileri, güvenlik önlemlerini ve kontrolleri yerinde inceledim.</p></article>
  <article><h3>Uluslararası projeler</h3><p>Kurumsal görevlerimin yanında farklı ülkelerde bağımsız denetimler yürüttüm. Bankacılık, teknoloji ve güvence ekipleriyle yerel gereklilikleri ve uluslararası kontrol beklentilerini birlikte değerlendirdim.</p></article>
 </section>
 <section class="atlas" aria-labelledby="atlas-title">
  <div class="eyeline"><i></i> DÜNYADA VE TÜRKİYE’DE</div>
  <h2 id="atlas-title">Çalıştığım şehirler</h2>
  <div class="atlas-layout panel">
   <div class="map-view">
    <div class="geo-layer" aria-hidden="true">
     <img src="/static/grc-akademi-v1/denetim-haritasi.svg" alt="">
     <div class="geo-marker"><b></b></div>
    </div>
    <div class="map-caption" aria-live="polite" aria-atomic="true"><h3></h3><p></p></div>
   </div>
   <div class="places"><p>Şehir seçerek çalışma alanımı görebilirsin.</p></div>
  </div>
 </section>
 <section class="teaching">
  <div class="eyeline"><i></i> DERSLERİMDE</div>
  <h2>Aynı risk, farklı kararlar</h2>
  <p>Bir üretim tesisinde ve bir bankada aynı erişim yetkisini inceleyelim. Birinde üretim hattı durabilir, diğerinde müşteri bilgileri açığa çıkabilir. Önce işin nasıl yürüdüğünü anlamak, sonra hangi kanıtı isteyeceğine karar vermek gerekir. Derslerde bu kararı birlikte veriyor, gerekçemizi kanıtlarla açıklıyoruz.</p>
  <a class="btn" href="#yollar">Öğrenme yollarını keşfet ${ic('arrow')}</a>
 </section>`
 drawExperienceMap()
}

// Locations and work areas from grcustasi.com/#denetim-haritasi.
// Coordinates use the same equirectangular projection as the Natural Earth paths.
function drawExperienceMap(){
 const banking='Bağımsız çalışmalar ve yerinde bankacılık denetimleri.'
 const business='Bağımsız çalışmalar, yerinde bankacılık ve KOBİ denetimleri.'
 const industry='Organize sanayi bölgelerinde KOBİ denetimleri.'
 const groups={
  'Türkiye':[
   ['İstanbul',29,41,'QNB Finansbank ve Garanti BBVA’da BT denetimi. '+banking],
   ['Ankara',32.86,39.93,'Savunma sanayii şirketlerinde denetim.'],
   ['İzmir',27.14,38.42,industry],['Manisa',27.43,38.61,industry],['Kahramanmaraş',36.93,37.58,industry]
  ],
  'Avrupa':[
   ['Brüksel',4.35,50.85,'Credendo ve KBC’de teknoloji kontrolleri. '+banking],
   ['Rotterdam',4.48,51.92,'Hollanda’da denetim çalışmaları.'],['Paris',2.35,48.86,'Fransa’da denetim çalışmaları.'],
   ['Prag',14.42,50.08,'Çekya’da denetim çalışmaları.'],['Varna',27.91,43.21,'Bulgaristan’da denetim çalışmaları.']
  ],
  'Asya Pasifik':[
   ['Singapur',103.82,1.35,'Denetim ve ikinci seviye kontrol hizmetleri.'],['Hong Kong',114.17,22.32,banking],
   ['Şanghay',121.47,31.23,business],['Tokyo',139.69,35.68,business],['Ho Chi Minh Kenti',106.63,10.82,business]
  ],
  'Amerika':[
   ['New York',-74,40.71,banking],['Los Angeles',-118.24,34.05,'İkinci seviye kontrol hizmetleri.']
  ]
 }
 const layer=$('.geo-layer'),marker=$('.geo-marker'),choices=$('.places')
 let active
 for(const [region,cities] of Object.entries(groups)){
  const group=document.createElement('div')
  const heading=document.createElement('h3')
  heading.textContent=region
  group.append(heading)
  for(const [city,lon,lat,detail] of cities){
   const button=document.createElement('button'),dot=document.createElement('span')
   const x=((180+lon)*1000/360-120)/810*100,y=((90-lat)*500/180-42)/350*100
   button.type='button'
   button.textContent=city
   button.setAttribute('aria-pressed','false')
   dot.style.left=x+'%'
   dot.style.top=y+'%'
   dot.title=city
   const select=()=>{
    if(active===button)return
    active?.setAttribute('aria-pressed','false')
    active=button
    button.setAttribute('aria-pressed','true')
    marker.style.left=dot.style.left
    marker.style.top=dot.style.top
    marker.classList.toggle('west',x<15)
    marker.classList.toggle('east',x>80)
    marker.querySelector('b').textContent=city
    $('.map-caption h3').textContent=city
    $('.map-caption p').textContent=detail
   }
   button.onclick=dot.onclick=select
   group.append(button)
   layer.append(dot)
   if(!active)select()
  }
  choices.append(group)
 }
}

// Kurumsal talepler öğrencilerin bireysel başvuru ve ödeme akışından bağımsızdır.
function corporate(){
 const recipient='volkan@grcustasi.com'
 const examples=[
  {
   title:'BT denetimi ve GRC',icon:'book',
   audience:'İç denetim, risk ve uyum ekipleri',
   question:'İşten ayrılan bir çalışanın hesabı hâlâ açık mı?',
   exercise:'Örnek bir personel listesini kullanıcı hesapları ve oturum kayıtlarıyla karşılaştırın. Yetkinin ne zaman kaldırıldığını doğrulayın, varsa gecikmenin etkisini belirleyin.',
   result:'Kanıta dayalı denetim bulgusu ve düzeltici eylem planı'
  },
  {
   title:'Siber güvenlik',icon:'lock',
   audience:'BT operasyonu, bulut ve güvenlik ekipleri',
   question:'Bir tedarikçi hangi verilere erişebiliyor?',
   exercise:'Örnek bulut ortamındaki rol tanımlarını tedarikçinin görevleriyle karşılaştırın. Gereksiz erişimleri ayırın ve yetkileri kimin, ne zaman gözden geçireceğini belirleyin.',
   result:'Rol ve yetki matrisi ile erişim gözden geçirme planı'
  },
  {
   title:'OT güvenliği',icon:'factory',
   audience:'Üretim, otomasyon ve tesis ekipleri',
   question:'Bakım bağlantısı üretim hattını nasıl etkiler?',
   exercise:'Örnek bir tesisin ağ şeması, bakım kayıtları ve erişim izinlerini birlikte inceleyin. Üretimi etkileyebilecek bağlantıları belirleyin ve alınacak önlemleri bakım takvimine göre sıralayın.',
   result:'Kritik bağlantı listesi ve önceliklendirilmiş kontrol planı'
  },
  {
   title:'Yönetim ve farkındalık',icon:'people',
   audience:'Yöneticiler ve iş birimleri',
   question:'Ödeme öncesinde banka bilgileri değişirse kim karar verir?',
   exercise:'Tedarikçiden gelmiş gibi görünen bir hesap değişikliği talebini ekipçe değerlendirin. Talebi bağımsız bir kanaldan doğrulayacak kişiyi, ödeme onayını ve şüphe durumunda bildirim yolunu belirleyin.',
   result:'Ekip için doğrulama, onay ve bildirim adımlarını gösteren karar akışı'
  }
 ]
 const extra={
  people:'M2 20v-2a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5v2 M12 6a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0 M16 3a3.5 3.5 0 0 1 0 7 M17 13a5 5 0 0 1 5 5v2',
  factory:'M3 21V4h4l1 9 6-4v4l7-4v12H3z M7 17h1m3 0h1m3 0h1',
  mail:'M3 5h18v14H3z M3 6l9 7 9-7',
  copy:'M9 9h11v12H9z M5 15H3V3h11v2',
  down:'M12 4v16m-6-6 6 6 6-6'
 }
 const icon=k=>extra[k]?'<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+extra[k]+'"/></svg>':ic(k)
 app.innerHTML=`<div class="corp">
  <section class="corp-hero panel">
   <div class="corp-art"><img src="/static/grc-akademi-v1/kurumsal.jpg" alt="Volkan Güler ve Kilit Kafa ile kurumsal eğitim atölyesi" width="1536" height="1024" fetchpriority="high"></div>
   <div class="corp-intro">
    <div class="eyeline"><i></i> GRC USTASI KURUMSAL</div>
    <h1>Kurumunuza özel<br><em>eğitim programları</em></h1>
    <p>Ekibinizin günlük işlerinden yola çıkalım. Denetimden üretim güvenliğine, sektörünüze uygun vakalarla uygulamalı bir program hazırlayalım.</p>
    <div class="buttons"><button class="btn" data-plan>Bize ulaşın ${icon('down')}</button><a class="corp-email" href="mailto:${recipient}?subject=Kurumsal%20e%C4%9Fitim%20talebi">${icon('mail')}${recipient}</a></div>
   </div>
  </section>
  <section class="audit-packages panel" aria-labelledby="audit-title">
   <img loading="lazy" src="/static/grc-akademi-v1/sekmeler/otomasyon.jpg" width="1536" height="1024" alt="">
   <div><div class="eyeline">KURUMSAL HİZMETLER</div>
    <h2 id="audit-title">BT denetimi ve güvenlik kontrolleri</h2>
    <article><h3>IT Audit</h3>
     <p>Denetim kapsamını kurumunuzun risklerine göre belirleyelim. Erişim yetkilerini, değişiklik kayıtlarını ve yedekleme kanıtlarını inceleyip bulguları öncelik sırasıyla raporlayalım.</p>
     <a href="mailto:${recipient}?subject=IT%20Audit"><span>Denetim talebi</span> · ${recipient}</a>
    </article>
    <article><h3>Periyodik güvenlik kontrolü</h3><strong>12 aylık paket</strong>
     <p>Birlikte belirlediğimiz takvimle güvenlik kontrollerini yıl boyunca tekrarlayalım. Her incelemede yeni riskleri, kapanan bulguları ve bekleyen aksiyonları izleyelim.</p>
     <a href="mailto:${recipient}?subject=12%20ayl%C4%B1k%20g%C3%BCvenlik%20kontrol%C3%BC"><span>Paket hakkında bilgi</span> · ${recipient}</a>
    </article>
   </div>
  </section>
  <section class="corp-cases" aria-labelledby="corp-head">
   <div class="eyeline"><i></i> ÖRNEK ATÖLYELER</div>
   <h2 id="corp-head">Ekibiniz hangi konuda gelişmek istiyor?</h2>
   <div class="corp-choices" role="group" aria-label="Atölye konusu">
    ${examples.map((x,i)=>`<button aria-pressed="false" aria-controls="corp-example" data-topic="${i}">${icon(x.icon)}${x.title}</button>`).join('')}
   </div>
   <div id="corp-example" class="panel" aria-live="polite" aria-atomic="true">
    <div class="case-story"><div><span>Örnek vaka</span><small></small></div><h3></h3><p></p></div>
    <div class="case-output"><span>${ic('done')} Atölye çıktısı</span><p></p><button data-plan>Bu konuyu görüşelim ${ic('arrow')}</button></div>
   </div>
  </section>
  <section class="corp-contact" aria-labelledby="plan-title">
   <div class="contact-person">
    <div class="eyeline"><i></i> İLETİŞİM</div>
    <h2 id="plan-title">Eğitimi birlikte planlayalım</h2>
    <p>Ekibinizi ve hedefinizi kısaca anlatın. İçeriği, süreyi, takvimi ve ücreti kurumunuzun ihtiyaçlarına göre birlikte netleştirelim.</p>
    <div class="corp-signature"><img src="/static/grc-akademi-v1/volkan-guler.jpg" alt="" width="64" height="64"><div><a href="#ben-kimim">Volkan Güler <small>CISA, CISM</small></a><a href="mailto:${recipient}">${recipient}</a></div></div>
    <button type="button" id="copy-address">${icon('copy')} E-posta adresini kopyala</button>
   </div>
   <form class="corp-form panel" id="corp-request">
    <label>Kurum adı<input name="company" maxlength="80" autocomplete="organization" placeholder="Kurumunuz"></label>
    <label>Katılımcı sayısı<input name="size" inputmode="numeric" type="number" min="1" max="999999" placeholder="Tahmini kişi sayısı"></label>
    <label class="wide">Eğitim konusu<select name="topic"><option value="">Birlikte belirleyelim</option>${examples.map(x=>'<option>'+x.title+'</option>').join('')}<option>Diğer / Birden fazla konu</option></select></label>
    <label class="wide">Eğitimden beklentiniz<textarea name="goal" rows="3" maxlength="400" placeholder="Örneğin, ekibimizin denetim kanıtlarını değerlendirip bulgu yazabilmesini istiyoruz."></textarea></label>
    <p class="wide">Alanlar isteğe bağlıdır. E-posta uygulamanızda taslak açılır. Göndermeden önce düzenleyebilirsiniz.</p>
    <div class="wide corp-send"><button type="submit" class="btn">${icon('mail')} E-posta taslağını aç</button><button type="button" id="copy-plan">${icon('copy')} Metni kopyala</button></div>
    <textarea class="wide" id="manual-copy" aria-label="Kopyalanacak metin" readonly hidden rows="5"></textarea>
    <div class="wide" role="status" id="corp-response"></div>
   </form>
  </section>
 </div>`
 const form=$('#corp-request'),fields=form.elements,choices=Array.from(app.querySelectorAll('[data-topic]'))
 const showExample=(index)=>{
  const x=examples[index]
  choices.forEach((el,i)=>el.setAttribute('aria-pressed',String(i===index)))
  $('.case-story small').textContent=x.audience
  $('.case-story h3').textContent=x.question
  $('.case-story p').textContent=x.exercise
  $('.case-output p').textContent=x.result
 }
 showExample(0)
 const feedback=$('#corp-response'),fallback=$('#manual-copy')
 function clean(){feedback.textContent='';fallback.hidden=true}
 function choose(i){
  showExample(i)
  fields.namedItem('topic').value=examples[i].title
  clean()
 }
 choices.forEach((el,i)=>el.onclick=()=>choose(i))
 form.oninput=clean
 fields.namedItem('topic').onchange=e=>{
  const i=examples.findIndex(x=>x.title===e.target.value)
  if(i>=0)showExample(i)
 }
 app.querySelectorAll('[data-plan]').forEach(button=>button.onclick=()=>{
  if(button.closest('.case-output'))choose(choices.findIndex(el=>el.getAttribute('aria-pressed')==='true'))
  const section=$('.corp-contact')
  section.setAttribute('tabindex','-1')
  section.focus({preventScroll:true})
  section.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'})
 })
 function draft(){
  const {company,size,goal,topic}=Object.fromEntries(new FormData(form))
  return ['Merhaba Volkan Bey,','',company.trim()?company.trim()+' için kurumsal eğitim planlıyoruz.':'Kurumumuz için eğitim planlıyoruz.',
   topic?'İlgilendiğimiz alan '+topic+'.':'Eğitim konusunu birlikte belirlemek istiyoruz.',
   size?'Yaklaşık '+size+' kişi katılacak.':null,goal.trim()?'\r\n'+goal.trim():null,
   '','Uygun program, süre, takvim ve ücret hakkında bilgi paylaşabilir misiniz?','','Teşekkürler.'].filter(v=>v!==null).join('\r\n')
 }
 form.onsubmit=e=>{
  e.preventDefault()
  clean()
  const body=encodeURIComponent(draft())
  feedback.textContent='E-posta uygulamanız açılmazsa metni kopyalayıp '+recipient+' adresine gönderebilirsiniz.'
  location.href='mailto:'+recipient+'?subject='+encodeURIComponent('Kurumsal eğitim talebi')+'&body='+body
 }
 async function copy(value,success){
  clean()
  try{
   await navigator.clipboard.writeText(value)
   feedback.textContent=success
  }catch{
   fallback.hidden=false;fallback.value=value;fallback.focus();fallback.select()
   feedback.textContent='Seçili metni kopyalayabilirsiniz.'
  }
 }
 $('#copy-plan').onclick=()=>{if(form.reportValidity())copy(draft(),'Taslak kopyalandı. Alıcı olarak '+recipient+' adresini kullanın.')}
 $('#copy-address').onclick=async e=>{
  const button=e.currentTarget
  await copy(recipient,'E-posta adresi kopyalandı.')
  if(fallback.hidden){button.innerHTML=ic('done')+' Adres kopyalandı';setTimeout(()=>{button.innerHTML=icon('copy')+' E-posta adresini kopyala'},2200)}
 }
}
