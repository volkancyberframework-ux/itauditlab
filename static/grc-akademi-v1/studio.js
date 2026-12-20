// Lightweight motion states built from the existing transparent character poses.
function mascot(action){
 const src={
  orbit:'/static/grc-akademi-v1/ai-kilit.png',wave:'/static/grc-akademi-v1/ai-kilit.png',travel:'/static/grc-akademi-v1/ai-kilit-kutla.png',
  inspect:'/static/grc-akademi-v1/ai-kilit-incele.png',study:'/static/grc-akademi-v1/ai-kilit-oku.png',cheer:'/static/grc-akademi-v1/ai-kilit-kutla.png',
  mail:'/static/grc-akademi-v1/ai-kilit.png',watch:'/static/grc-akademi-v1/ai-kilit-incele.png'
 }[action]
 return `<span aria-hidden="true" class="kk-motion" data-action="${action}"><img src="${src}" alt="" draggable="false"><i></i></span>`
}
// Keep the indicator outside the content replaced by each navigation.
const loader=document.getElementById('kk-loader')
let loaderTimer,loaderCycle=0
function hideLoader(){
 clearTimeout(loaderTimer)
 loader.hidden=true
 loaderCycle++
}
function startLoader(label){
 clearTimeout(loaderTimer)
 const cycle=++loaderCycle
 loader.querySelector('.kk-label').textContent=label
 loader.hidden=false
 loaderTimer=setTimeout(hideLoader,12000)
 return cycle
}
function revealRoute(){
 const main=document.getElementById('app')
 main.removeAttribute('aria-busy')
 if(document.querySelector('dialog[open]')||location.hash.startsWith('#dogrula/'))return hideLoader()
 const cycle=startLoader('Yükleniyor…')
 const started=performance.now()
 const artwork=main.querySelector('img[fetchpriority="high"],.scene-frame img')
 const ready=()=>{
  if(cycle!==loaderCycle)return
  clearTimeout(loaderTimer)
  loaderTimer=setTimeout(hideLoader,Math.max(0,850-(performance.now()-started)))
 }
 if(artwork&&!artwork.complete){
  artwork.addEventListener('load',ready,{once:true})
  artwork.addEventListener('error',ready,{once:true})
  clearTimeout(loaderTimer)
  loaderTimer=setTimeout(hideLoader,4000)
 }else ready()
}
function setupEntryMotion(){
 window.addEventListener('pagehide',hideLoader)
 for(const link of document.querySelectorAll('#account,#end-account')){
  const reset=()=>{link.removeAttribute('aria-busy');link.innerHTML=mascot('wave')+'Öğrenci girişi'}
  let timer
  reset()
  link.addEventListener('click',e=>{
   if(e.defaultPrevented||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return
   clearTimeout(timer)
   startLoader('Öğrenci girişi açılıyor…')
   link.setAttribute('aria-busy','true')
   link.innerHTML=mascot('orbit')+'Açılıyor…'
   timer=setTimeout(reset,12000)
  })
  window.addEventListener('pageshow',()=>{clearTimeout(timer);reset()})
 }
}
function watchMedia(video){
 if(!video||video.parentElement.classList.contains('kk-player'))return
 const wrap=document.createElement('div')
 wrap.className='kk-player'
 video.before(wrap);wrap.append(video)
 const badge=document.createElement('div')
 badge.className='kk-buffer';badge.hidden=true
 badge.innerHTML=mascot('watch')+'<span role="status">Video yükleniyor…</span>'
 wrap.append(badge)
 let timer,expire
 function ready(){
  clearTimeout(timer);clearTimeout(expire);badge.hidden=true
 }
 function wait(){
  ready()
  timer=setTimeout(()=>{
   if(!video.isConnected||video.error||video.ended)return
   badge.hidden=false
   expire=setTimeout(ready,12000)
  },260)
 }
 for(const name of ['loadedmetadata','playing','canplay','seeked','pause','error','ended','abort'])video.addEventListener(name,ready)
 video.addEventListener('waiting',wait)
 if(video.readyState===0)wait()
}
// Public practice data is separate from the graded questions.
function practice(lesson,i,j){
 const [evidence,yes,no]=[
  ["Ödeme kaydında onay alanı boş.", "Onay kaydı eksik.", "Ödeme kesinlikle hatalı."],
  ["Bir hesap personel ayrıldıktan iki gün sonra kapanmış.", "Hesap kapanışı iki gün sonra gerçekleşti.", "Bu iki günde işlem yapıldı."],
  ["Sürüm sisteme pazartesi yüklendi. Onay salı günü verildi.", "Onay dağıtımdan sonra verilmiş.", "Sürüm veri kaybına yol açtı."],
  ["Talep kapalı görünüyor, yeniden test kaydı yok.", "Düzeltme henüz doğrulanamadı.", "Hata kesin olarak giderildi."],
  ["Envanterde üç hizmetin sorumlu alanı boş.", "Üç hizmet için sorumlu kaydı eksik.", "Bu hizmetleri hiç kimse yönetmiyor."],
  ["Risk kartında etki puanı 5, olasılık alanı boş.", "Olasılık puanı eksik.", "Olasılık da 5 olmalı."],
  ["Prosedür onayı kimin vereceğini açıklıyor. Ne sıklıkta kontrol yapılacağı belirtilmemiş.", "Kontrol sıklığı yazılmamış.", "Kontrol hiç yapılmıyor."],
  ["Yedek hat alımı onaylandı. Kurulum kaydı yok.", "Alım onayı verilmiş.", "Yedek hat devrede."],
  ["Süreç çiziminde etiketleme istasyonu yok.", "Çizimin kapsamı teyit edilmeli.", "İstasyon çalışmıyor."],
  ["Bakım listesindeki üç cihazdan birine sahip atanmamış.", "Bir cihazın sahibi kayıtta eksik.", "Cihaz bakımsız."],
  ["Servis formunda iki teknisyen adı ve tek bir imza var.", "Formda bir imza var.", "Sahaya tek kişi gelmiş."],
  ["Tatbikat 14.00’te başladı. Kayıt 15.10’da kesiliyor.", "Son kayıt başlangıçtan 70 dakika sonra.", "Hizmet 70 dakikada geri geldi."],
  ["Plan sekiz süreci listeliyor. İkisinde risk puanı yok.", "İki sürecin puanı eksik.", "Bu iki süreç risksiz."],
  ["İncelemeye verilen görüntüde tarih alanı kesilmiş.", "Görüntünün dönemi teyit edilmeli.", "Görüntü önceki yıla ait."],
  ["Teknik test tamamlandı. Kullanıcı kabul raporu taslak.", "Kabul raporu henüz kesinleşmemiş.", "Kullanıcılar ürünü reddetti."],
  ["İncelenen beş dosyanın ikisinde tarih yok.", "Örneklemde iki dosya tarihsiz.", "Tüm dosyaların yüzde 40’ı tarihsiz."],
  ["Hedef daha az kesinti. Sunumda sadece lisans adedi var.", "Kesinti süresine dair ölçüm gerekli.", "Hizmet kalitesi arttı."],
  ["Risk kabul formunda onaylayan kişinin adı yok.", "Onay yetkisi teyit edilmeli.", "Onaylayan kişi yetkisiz."],
  ["Proje önerilerinin yalnızca ikisinde beklenen etki hesaplanmış.", "Etki karşılaştırması eksik.", "Diğer projelerin etkisi sıfır."],
  ["Risk komitesinin kararında aksiyon sahibi belirtilmemiş.", "Kararda sorumlu belirtilmemiş.", "Aksiyon başarısız oldu."],
  ["Kapsam belgesinde yeni şubenin adı geçmiyor.", "Şubenin kapsamı ayrıca teyit edilmeli.", "Şubede hiçbir kontrol yok."],
  ["Bir kontrol listede kapsam dışı işaretlenmiş. Gerekçe alanı boş.", "Kararın nedeni kayıtta yok.", "Kontrol gereksiz."],
  ["İç denetim planında denetçi ile süreç sahibi aynı kişi.", "Bağımsızlık değerlendirilmeli.", "Raporda mutlaka hata var."],
  ["Eğitim yapıldı. Sonraki döneme ait ölçüm sunulmadı.", "Eğitimin etkisini görmek için veri eksik.", "Hata oranı düştü."],
  ["Çalışma dosyasında telefon numaraları var. Analiz yalnızca tutarları kullanıyor.", "Telefon alanının gerekliliği sorgulanmalı.", "Her alan analiz için gerekli."],
  ["İki kayıtta aynı tutar ve farklı sipariş kodları var.", "Tutarlar aynı.", "İşlemler mükerrer."],
  ["Model 40 işleme uyarı verdi, 10 uyarı uzman tarafından doğrulandı.", "10 uyarı doğrulandı.", "40 işlemin tamamı hatalı."],
  ["Bir model çıktısı kayda eklenmiş, inceleyen hanesi boş.", "İnsan incelemesi teyit edilmeli.", "Çıktı kesinlikle yanlış."],
  ["Üç ilandan ikisi vaka sunumu istiyor.", "İki ilan vaka sunumu istiyor.", "Bütün işverenler sunum bekliyor."],
  ["Aday 50 kayıt inceledi, 4 istisna bildirdi.", "Dört istisna bildirilmiş.", "Dört olayın tümü düzeltilmiş."],
  ["Aday, örnek raporda kendi katkısını açıklamış.", "Adayın yaptığı işi inceleyebiliriz.", "Aday bütün projeyi tek başına yönetti."],
  ["İlk hafta iki ekip görüşmesi planlandı.", "İki görüşme takvimde.", "Görüşmeler tamamlandı."],
  ["The reviewer requested a dated copy of the report.", "A dated report was requested.", "The reviewer approved the report."],
  ["The owner offered to show a sample next week.", "A sample was offered.", "The sample has already been reviewed."],
  ["Two forms were missing signatures.", "Two forms lacked signatures.", "All forms were invalid."],
  ["The team agreed on a deadline but left the owner field blank.", "A deadline was agreed.", "An owner was assigned."],
  ["Sözleşme, kullanıcı onayını müşteriye veriyor.", "Onay sorumluluğu müşteride.", "Sağlayıcı her hesabı onaylıyor."],
  ["Bulut raporunda iki kaynağın sahibi görünmüyor.", "Sahiplik bilgisi eksik.", "İki kaynak da kullanılmıyor."],
  ["Listede 20 hesap, inceleme raporunda 18 hesap var.", "İki liste mutabık değil.", "İki hesap kötüye kullanılmış."],
  ["Faturanın yüzde 15’inde maliyet merkezi yok.", "Harcamanın bir kısmı birime bağlanamamış.", "Bu harcama gereksiz."],
  ["Raporda 700 satır, aktarımda 698 satır var.", "Analiz dosyasında iki satır daha az var.", "İki kayıt kalıcı olarak silinmiş."],
  ["İki sipariş aynı tutarda ve farklı numarada.", "Tutar tek başına benzersiz değil.", "Siparişler aynı."],
  ["Dokuz işlem 100 TL altında. Bir işlem 900 TL.", "900 TL’lik kayıt diğerlerinden ayrışıyor.", "900 TL’lik kayıt hatalı."],
  ["İki dönemde de üç hata var. İkinci dönem işlem sayısı iki katı.", "İkinci dönemin hata oranı daha düşük.", "Hata oranları aynı."],
  ["Bir teslimat hizmetinin kayıtlı alternatifi yok.", "Alternatifler teyit edilmeli.", "Piyasada başka sağlayıcı yok."],
  ["Sözleşmede hedef yazıyor, gerçekleşen süre paylaşılmadı.", "Gerçekleşen süre teyit edilmeli.", "Hedef kesin olarak karşılandı."],
  ["Tedarikçinin sunduğu rapor farklı bir lokasyonu kapsıyor.", "İlgili lokasyon için kanıt gerekli.", "İncelenen lokasyon da kapsamda."],
  ["Veri iadesi planında teslim alacak birim belirtilmemiş.", "Teslim sorumlusu netleştirilmeli.", "Veri iade edilmedi."],
  ["Model envanterindeki sürüm ile pilot kaydı farklı.", "Hangi sürümün test edildiği teyit edilmeli.", "Yeni model daha iyi sonuç üretiyor."],
  ["İki grupta beşer hata var. Grup büyüklükleri farklı.", "Hata sayıları eşit.", "Hata oranları eşit."],
  ["İnceleme ekranında itiraz düğmesi yok.", "İtiraz süreci ayrıca incelenmeli.", "Kurumda itiraz mümkün değil."],
  ["Yeni sürümün iki testi tamamlandı. Üçüncü test sürüyor.", "Bir test devam ediyor.", "Üç test de başarılı."],
  ["Aynı kesinti için dört ekip bildirim yaptı.", "Dört bildirim var.", "Dört ayrı kesinti yaşandı."],
  ["İki kaynağın saat dilimi belirtilmemiş.", "Saatlerin karşılaştırılabilirliği teyit edilmeli.", "İki olay eş zamanlı."],
  ["İlk duyuru etkilenen hizmeti belirtiyor. Neden araştırılıyor.", "Etkilenen hizmet açıklanmış.", "Kök neden doğrulanmış."],
  ["Hizmet açıldı. Bekleyen kayıt sayısı bilinmiyor.", "Bekleyen kayıtlar kontrol edilmeli.", "Bütün talepler sonuçlandı."],
  ["İki uygulama aynı kimlik hizmetine bağlı.", "Ortak bir bağımlılık var.", "Uygulamalar birbirinden tamamen bağımsız."],
  ["Kurtarma hedefi iki saat, tatbikat bitiş saati eksik.", "Gerçekleşen süre teyit edilemiyor.", "Hedef kesin olarak aşıldı."],
  ["Yedekleme 12.00’de başladı. Sonuç kaydı henüz yok.", "Başlangıç saati biliniyor.", "Yedek başarıyla doğrulandı."],
  ["Tatbikata yedi birim davet edildi. Beşi katılım bildirdi.", "Beş birim katılımını teyit etti.", "Yedi birim de katıldı."],
  ["Form verisi iki rapora aktarılıyor.", "İki aktarım var.", "İki raporu aynı kişiler görüyor."],
  ["Bölgesel satış raporunda çalışanın doğum tarihi yer alıyor.", "Bu alanın rapordaki amacı incelenmeli.", "Bütün veriler anonim."],
  ["Arşivde yaşı 180 günü geçen üç dosya var. Saklama kuralı verilmedi.", "Üç dosya 180 günden eski.", "Üçü de süreyi aştı."],
  ["Bir sütunun görünürlüğü kapatılmış.", "Sütun gizlenmiş.", "Değerler dosyadan silinmiş."],
  ["Okuma rolünde bir yazma izni görünüyor.", "İznin gerekçesi sorgulanmalı.", "Kullanıcı veriyi değiştirdi."],
  ["Yeni rol açıldı, eski rolü kapatma kaydı yok.", "Eski rolün durumu teyit edilmeli.", "Eski rol kapandı."],
  ["Kapanış kaydı açıldı. Uygulama sonucu bekleniyor.", "Kapanış talebi var.", "Hesap artık erişemiyor."],
  ["Yetki raporunda aynı kişiye ait iki hesap var.", "Hesapların kullanım amacı araştırılmalı.", "Yetki kötüye kullanılmış."],
  ["Altı kaynağın beşinden log alındı.", "Bir kaynak için veri eksik.", "Altı kaynak da çalışıyor."],
  ["Aynı kaydın iki sistemdeki saatleri farklı.", "Saat uyumu incelenmeli.", "İşlem iki kez yapıldı."],
  ["Aynı saniyede iki farklı işlem numarası var.", "İşlem numaraları farklı.", "Tek işlem var."],
  ["Kayıt akışında 10 dakikalık boşluk görülüyor.", "Kayıt kaynağı kontrol edilmeli.", "Bu sürede hiç işlem olmadı."],
  ["Prosedürde kontrol sıklığı belirtilmemiş.", "Sıklık ölçütü netleştirilmeli.", "Kontrol günlük uygulanmalı."],
  ["On dosyadan birinde tarih eksik.", "Örneklemde bir dosya tarihsiz.", "Arşivin tamamında aynı oran geçerli."],
  ["Raporda gecikme kaydı var, zararın tutarı yok.", "Gecikme kayıtlarda yer alıyor.", "Şirket para cezası ödedi."],
  ["Kapanışta sadece e-posta beyanı verilmiş.", "Uygulama kanıtı istenmeli.", "Sorun kesin olarak giderildi."],
  ["Rapordaki cihaz sayısı envanterden üç az.", "Listeler karşılaştırılmalı.", "Üç cihaz kayıp."],
  ["Test yalnızca tek bir işletim sisteminde yapıldı.", "Test kapsamı sınırlı.", "Her sürüm uyumlu."],
  ["İstisna kaydında bitiş tarihi yok.", "İstisna süresi netleştirilmeli.", "Kalıcı onay verilmiş."],
  ["Kurulum listesinde beş cihazdan yanıt alınamadı.", "Beş cihazın durumu teyit edilmeli.", "Beş kurulum da başarısız."],
  ["Komite tutanağında karar sahibi yok.","Karar sahibini teyit etmek gerekir.","Riskler reddedilmiş."],
  ["Dört bölgeden yalnızca biri rapor sundu.","Bir bölge rapor sundu.","Diğer üç bölgede izleme yok."],
  ["Hedef 30 dakika, ölçüm 45 dakika.","Hedef 15 dakika aşıldı.","Hedef karşılandı."],
  ["Aksiyonun sahibi belli, bitiş tarihi boş.","Bitiş tarihi belirsiz.","Aksiyon gecikti."],
  ["Beş cihazın sahibi alanı boş.","Sahiplik bilgisi eksik.","Cihazların sahibi yok."],
  ["Rol değişim tarihi 5 Mart, eski yetki 8 Mart’ta kaldırılmış.","Eski yetki üç gün sonra kaldırılmış.","Eski yetki üç gün kullanılmış."],
  ["İki günlük kayıtta saat bilgisi yok.","İşlem sırası netleşmeli.","Hiç işlem yapılmamış."],
  ["Yedek alındı, geri yükleme denenmedi.","Yedek görevi tamamlanmış.","Kurtarma süresi doğrulanmış."],
  ["Yatırım bütçesi var, fayda hedefi yok.","Beklenen fayda belirsiz.","Yatırım zarar etti."],
  ["Yeni uygulamanın hedefi işlem süresini azaltmak.","İşlem süresi ölçülmeli.","Satın alma hedefi sağladı."],
  ["Üç uygulayıcı atanmış, onaylayan belirtilmemiş.","Onaylayanın kim olduğu belirsiz.","Üçü de onay yetkilisi."],
  ["İlk ay 20, ikinci ay 30 hata var. İşlem sayıları yok.","Hata adedi arttı.","Hata oranı arttı."],
  ["Arşivde üç belgenin sınıf etiketi eksik.","Üç belgenin etiketi eksik.","Tüm belgeler herkese açık."],
  ["Çıkış kaydı var, kart teslim alanı boş.","Kart teslimi teyit edilmeli.","Kart kesinlikle kaybolmuş."],
  ["Giriş saati var, çıkış saati eksik.","Ziyaret süresi belirsiz.","Ziyaretçi hâlâ içeride."],
  ["Adlar maskeli, telefon numaraları okunuyor.","Telefon numaraları açık.","Veri tamamen anonim."]
 ][i*4+(j%4)]
 const english=i===8
 const q=english?'Which statement follows from the evidence?':['Hangi yorum kanıtla destekleniyor?','Hangi çıkarım için ek kanıt gerekir?','Rapora hangi ifadeyi eklersin?','Hangisi kanıtın gösterdiğinden daha ileri gider?'][j%4]
 const flip=!english&&j%2===1
 return {...lesson,scenario:'Örnek vaka · '+lesson.title+'. '+evidence,evidence,q,choices:(i+j)%3===0?[no,yes]:[yes,no],answer:flip?no:yes,
 why:english?'The record only supports this conclusion. '+yes:(flip?'Bu iddiayı doğrulamak için ek kayıt gerekir. ':'Gözlemi kaydın gösterdiğiyle sınırla. ')+yes,hasPdf:true}
}

let openKilit, setKilitContext, kilitOpened, kilitReact
function setupKilit(){
 const dock=document.createElement('div')
 dock.id='kilit'
 dock.innerHTML=`<button id="kilit-buddy" aria-controls="kilit-chat" aria-expanded="false" aria-label="Kilit Kafa AI’a sor" title="Soru sormak için tıkla. Sürükleyerek veya yön tuşlarıyla taşı.">
 <span class="k-figure"><img draggable="false" src="/static/grc-akademi-v1/ai-kilit.png" alt=""><b>AI</b><span class="k-stars" aria-hidden="true"></span></span></button>
 <div class="k-bubble" hidden aria-hidden="true"></div>
 <section id="kilit-chat" role="dialog" aria-labelledby="kilit-title" hidden>
 <div class="k-top">${mascot('wave')}<div><strong id="kilit-title">Kilit Kafa AI</strong><small>Önizleme · 15 Ocak’ta başlıyor</small></div>
 <button type="button" id="k-settings" aria-label="Karakter ayarları" aria-controls="k-options" aria-expanded="false"><svg width="20" height="20" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><circle cx="4" cy="10" r="1.6"/><circle cx="10" cy="10" r="1.6"/><circle cx="16" cy="10" r="1.6"/></svg></button>
 <button type="button" id="k-close" aria-label="Sohbeti kapat">×</button></div>
 <div id="k-options" hidden>
 <div class="k-modes" role="group" aria-label="Karakter modu">
 <button data-mode="gezgin">Gezgin</button><button data-mode="odak">Odak</button><button data-mode="sakin">Sakin</button></div>
 <small class="k-mode-note"></small>
 <div class="k-tools"><button>Sohbeti temizle</button><button>Konumu sıfırla</button></div></div>
 <p class="k-context"></p><div class="k-stream" role="log"></div>
 <p class="k-notice"></p>
 <form id="k-check">
  <label>E-posta adresin<input type="email" name="email" required maxlength="254" autocomplete="email" placeholder="ad@ornek.com"></label>
  <label hidden>Doğrulama kodu<input name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" placeholder="6 haneli kod" disabled></label>

  <small role="status" aria-live="polite"></small>
  <button class="k-confirm">Doğrulama kodu gönder</button>
  <small class="k-policy">Doğrulama ve teklif için kullanılır. <a href="https://www.grcustasi.com/yasal/kvkk/" target="_blank" rel="noopener noreferrer">KVKK Aydınlatma</a></small>
  <div hidden><button type="button" class="k-resend">Tekrar gönder</button><button type="button" class="k-change">E-postayı değiştir</button></div>
 </form><div class="k-benefit"></div>
 <div class="k-compose"><textarea maxlength="800" placeholder="Sorunu yaz…" rows="2" aria-label="Kilit Kafa’ya sorunu yaz"></textarea><button aria-label="Soruyu ekle">${ic('arrow')}</button></div>
 </section>`
 document.body.append(dock)
 const buddy=$('#kilit-buddy'),panel=$('#kilit-chat'),input=panel.querySelector('textarea'),messages=$('.k-stream')
 const figure=$('.k-figure'),sprite=figure.querySelector('img'),stars=$('.k-stars'),bubble=$('.k-bubble')
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const poses={selam:'/static/grc-akademi-v1/ai-kilit.png',oku:'/static/grc-akademi-v1/ai-kilit-oku.png',incele:'/static/grc-akademi-v1/ai-kilit-incele.png',kutla:'/static/grc-akademi-v1/ai-kilit-kutla.png'}
 for(const src of Object.values(poses)){const img=new Image();img.src=src}
 const modes={gezgin:'Etrafı keşfeder, derslerde sana eşlik eder.',odak:'Yerinde kalır. Sorulara ve komutlara tepki verir.',sakin:'Hareketler ve konuşma balonları kapalı.'}
 let context='',drag=null,moved=false,pos=null,from=null,mode='gezgin',speechTimer,idleTimer,poseTimer
 try{
  const point=JSON.parse(sessionStorage.kilitPoint||'null')
  if(point&&Number.isFinite(point.x)&&Number.isFinite(point.y))pos=point
  if(Object.hasOwn(modes,localStorage.kilitMode))mode=localStorage.kilitMode
 }catch{}
 const remember=()=>{try{sessionStorage.kilitPoint=JSON.stringify(pos)}catch{}}
 const clamp=(n,max)=>Math.max(8,Math.min(n,max-8))
 const playing=()=>{const v=$('.viewer video');return v&&!v.paused}
 const quiet=()=>document.hidden||!panel.hidden||drag||dialog.open||$('nav.open')||playing()
 function place(){
  const w=innerWidth,h=innerHeight,bw=buddy.offsetWidth,bh=buddy.offsetHeight
  const x=clamp(pos?.x??w-bw-(w<700?9:18),w-bw)
  let y=clamp(pos?.y??h-bh-20,h-bh)
  // Keep the default position clear of answers and video controls. A manual drop always wins.
  if(!pos){
   const selectors='header button,.academy-end a,.academy-end button,.academy-end h2,main button,main input,main textarea,main video,main a:not(.cards a),.details,.out,.name h1,.trial-strip,#body p,#body b,.pass-details,.banner .selection,.banner .hero-points,.banner h1,.hero-intro'
   const boxes=[...document.querySelectorAll(selectors)].flatMap(el=>{
    if(el.matches('#body p,#body b,.name h1')){
     const range=document.createRange();range.selectNodeContents(el)
     return Array.from(range.getClientRects())
    }
    return [el.getBoundingClientRect()]
   }).filter(r=>r.width&&r.height&&r.right>x-(context?14:w<700?16:34)&&r.top<h&&r.bottom>0)
   let best=Infinity
   for(let a=y;a>=8;a-=6){
    const overlap=boxes.reduce((sum,r)=>sum+Math.max(0,Math.min(a+bh+6,r.bottom)-Math.max(a-10,r.top)),0)
    if(overlap<best){best=overlap;y=a}
    if(!best)break
   }
  }
  buddy.style.left=x+'px';buddy.style.top=y+'px'
  buddy.style.setProperty('--k-step',(x>w/2?-1:1)*(context?12:w<700?17:34)+'px')
  buddy.style.setProperty('--k-up',y<38?'0px':'-13px')
  if(!bubble.hidden){
   const sw=bubble.offsetWidth,sh=bubble.offsetHeight,left=x>w/2
   const side=left?x-sw-9:x+bw+9,beside=side>=6&&side+sw<=w-6
   bubble.style.left=clamp(beside?side:x+(bw-sw)/2,w-sw)+'px'
   bubble.style.top=clamp(beside?y+(bh-sh)/2:y>sh+24?y-sh-14:y+bh+12,h-sh)+'px'
   bubble.dataset.side=beside?(left?'right':'left'):'none'
  }
  if(panel.hidden)return
  const vw=window.visualViewport,ph=vw?.height||h,pt=vw?.offsetTop||0
  panel.style.maxHeight=Math.max(120,ph-16)+'px'
  panel.style.left=clamp(x>w/2?x-panel.offsetWidth-10:x+bw+10,w-panel.offsetWidth)+'px'
  panel.style.top=pt+clamp(y-pt+bh/2-panel.offsetHeight/2,ph-panel.offsetHeight)+'px'
 }
 function dismiss(){clearTimeout(speechTimer);bubble.hidden=true}
 function neutral(){
  clearTimeout(poseTimer)
  sprite.src=poses.selam
  buddy.dataset.pose='selam'
  stars.replaceChildren()
 }
 function flash(count){
  if(reduced.matches||mode==='sakin')return
  stars.replaceChildren()
  for(let i=0;i<count;i++){
   const a=-1.12+2.24*i/(count-1),r=(i%2?48:67)
   const star=document.createElement('i')
   star.style.setProperty('--dx',Math.sin(a)*r+'px')
   star.style.setProperty('--dy',-Math.cos(a)*r+'px')
   star.style.animationDelay=i*75+'ms'
   star.addEventListener('animationend',()=>star.remove(),{once:true})
   stars.append(star)
  }
 }
 function perform(pose,text){
  if(quiet()||mode==='sakin')return
  dismiss();clearTimeout(poseTimer)
  buddy.dataset.pose=pose
  sprite.src=poses[pose]
  flash(pose==='kutla'?9:5)
  if(text){
   bubble.textContent=text;bubble.hidden=false;place()
   speechTimer=setTimeout(dismiss,3900)
  }
  poseTimer=setTimeout(neutral,4550)
 }
 // Save only the next prompt number, never a visitor's questions.
 const prompts=[
  ['selam','Beni Volkan aylarca eğitti. Hadi, başlayalım!'],
  ['incele','İlk denetiminde hangi kanıtı isterdin?'],
  ['oku','CISA mı, CISM mi? Senin hedefin hangisi?'],
  ['kutla','Birlikte bir denetim vakası çözelim mi?'],
  ['incele','Bir ekran görüntüsü sence tek başına yeterli kanıt mı?'],
  ['selam','Nereden başlayacağını biliyor musun? Öğrenme yollarına göz at.'],
  ['oku','Bir riski yönetime tek cümlede nasıl anlatırdın?'],
  ['incele','Bir fabrikanın denetiminde önce nereye bakardın?'],
  ['kutla','E-postanı doğruladığında açılan sürprizi gördün mü?'],
  ['selam','Bugün hangi becerini geliştirmek istersin?']
 ]
 let nextPrompt=0
 function readPrompt(){
  try{
   const stored=Number(localStorage.getItem('kilitNextPrompt'))
   if(Number.isInteger(stored)&&stored>0&&stored<prompts.length)nextPrompt=stored
  }catch{}
 }
 readPrompt()
 function later(ms){
  clearTimeout(idleTimer)
  if(mode!=='gezgin'||reduced.matches)return
  idleTimer=setTimeout(()=>{
   if(quiet()||!loader.hidden||buddy.matches(':hover,:focus-visible')||document.activeElement?.matches('input,textarea')){
    later(2500)
    return
   }
   readPrompt()
   if(data.kilit&&nextPrompt===8)nextPrompt++
   perform(...prompts[nextPrompt])
   nextPrompt=nextPrompt===prompts.length-1?1:nextPrompt+1
   try{localStorage.setItem('kilitNextPrompt',String(nextPrompt))}catch{}
   later(context?24000:15000)
  },ms)
 }
 function selectMode(next){
  mode=next;dock.dataset.mode=mode
  dock.querySelectorAll('[data-mode]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.mode===mode)))
  $('.k-mode-note').textContent=modes[mode]
  dismiss();neutral();place();later(1300)
 }
 dock.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{
  selectMode(b.dataset.mode)
  try{localStorage.kilitMode=mode}catch{}
 })
 const settingsBtn=$('#k-settings'),options=$('#k-options')
 function optionsOpen(show){
  options.hidden=!show;settingsBtn.setAttribute('aria-expanded',String(show));place()
 }
 settingsBtn.onclick=()=>optionsOpen(options.hidden)
 const close=(restore=true)=>{
  options.hidden=true;settingsBtn.setAttribute('aria-expanded','false')
  panel.hidden=true;buddy.setAttribute('aria-expanded','false')
  if(restore)(from?.isConnected?from:buddy).focus({preventScroll:true})
 }
 kilitOpened=()=>!panel.hidden
 kilitReact=(pose,text)=>{perform(pose,text);later(17000)}
 setKilitContext=title=>{
  if(context!==title){dismiss();neutral()}
  context=title;close(false)
  messages.replaceChildren();input.value=''
  requestAnimationFrame(place)
 }
 const check=$('#k-check'),mail=check.elements.email,pin=check.elements.code,notice=check.querySelector('[role=status]'),submit=$('.k-confirm')
 const change=$('.k-change'),resend=$('.k-resend')
 let sending=false
 function step(sent){
  mail.readOnly=sent;pin.disabled=!sent;pin.required=sent
  pin.parentElement.hidden=change.parentElement.hidden=!sent
  pin.value='';notice.textContent=''
  submit.textContent=sent?'Doğrula ve sürprizi aç':'Doğrulama kodu gönder'
  $('.k-policy').hidden=sent
  $('.k-notice').hidden=sent
 }
 function refreshKilit(){
  const verified=!!data.kilit
  $('.k-context').textContent=context
  $('.k-context').hidden=!context||!verified
  $('.k-notice').hidden=!verified&&!pin.disabled
  $('.k-notice').textContent=verified?'Önizlemede soruların taslak olarak kalır.':'E-postanı doğrula, sürprizini aç.'
  check.hidden=verified
  $('.k-benefit').replaceChildren(...(verified?[kilitOffer()]:[]))
  $('.k-compose').hidden=$('.k-tools button').hidden=!verified
  place()
 }
 openKilit=()=>{
  from=document.activeElement
  dismiss();neutral()
  if(!mail.value&&data.profile)mail.value=data.profile.email
  panel.hidden=false;buddy.setAttribute('aria-expanded','true');refreshKilit()
  ;(data.kilit?input:pin.disabled?mail:pin).focus({preventScroll:true})
 }
 change.onclick=()=>{step(false);mail.focus();place()}
 async function verify(send){
  if(sending||!mail.reportValidity())return
  sending=true
  submit.disabled=change.disabled=resend.disabled=true
  mail.readOnly=true
  notice.textContent=''
  const label=submit.textContent
  submit.innerHTML=mascot('orbit')+(send?'Kod gönderiliyor…':'Kontrol ediliyor…')
  submit.setAttribute('aria-busy','true')
  place()
  try{
   const payload={email:mail.value.trim(),action:send?'send':'check'}
   if(!send)payload.code=pin.value
   const result=await request('/akademi-vitrin/dogrula/',payload)
   if(result.verified&&result.kilit){
    data.kilit=result.kilit
    step(false);mail.value=''
    refreshKilit()
    if(!panel.hidden){panel.scrollTop=0;input.focus({preventScroll:true})}
   }else if(send){
    step(true)
    notice.textContent='Kod gönderildi. 10 dakika geçerli.'
    if(!panel.hidden)pin.focus()
   }
  }catch(err){notice.textContent=err.message;if(!send)pin.select()}
  finally{
   if(submit.querySelector('.kk-motion'))submit.textContent=label
   submit.removeAttribute('aria-busy')
   sending=false;mail.readOnly=!pin.disabled;submit.disabled=change.disabled=resend.disabled=false;place()
  }
 }
 check.onsubmit=e=>{e.preventDefault();verify(pin.disabled)}
 resend.onclick=()=>verify(true)
 function add(){
  if(!data.kilit)return
  if(!input.value.trim())return
  const msg=document.createElement('div')
  msg.textContent=input.value.trim()
  messages.append(msg);input.value='';place();messages.scrollTop=messages.scrollHeight;input.focus({preventScroll:true})
 }
 $('.k-compose button').onclick=add
 input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();add()}}
 $('.k-tools button').onclick=()=>{messages.replaceChildren();input.value='';place()}
 $('.k-tools button:last-child').onclick=()=>{pos=null;remember();place()}
 $('#k-close').onclick=()=>close()
 document.addEventListener('keydown',e=>{if(!panel.hidden&&e.key==='Escape'){if(!options.hidden){optionsOpen(false);settingsBtn.focus()}else close()}})
 document.addEventListener('pointerdown',e=>{if(!panel.hidden&&!dock.contains(e.target)&&!e.target.closest('.ask-kilit'))close(false)})
 buddy.onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0)return
  const r=buddy.getBoundingClientRect()
  dismiss();moved=false;drag={x:e.clientX,y:e.clientY,l:r.left,t:r.top,id:e.pointerId}
  buddy.setPointerCapture(e.pointerId)
 }
 buddy.onpointermove=e=>{
  if(drag?.id!==e.pointerId)return
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y
  if(!moved&&Math.hypot(dx,dy)<5)return
  moved=true;pos={x:drag.l+dx,y:drag.t+dy};place()
 }
 buddy.onlostpointercapture=()=>{drag=null;if(moved){remember();flash(5)}}
 buddy.onclick=e=>{if(moved&&e.detail){moved=false;return}if(panel.hidden)openKilit();else close()}
 buddy.onkeydown=e=>{
  const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key]
  if(!dir)return
  e.preventDefault();dismiss();const r=buddy.getBoundingClientRect()
  pos={x:r.left+dir[0]*24,y:r.top+dir[1]*24};place();remember()
 }
 let settle
 window.addEventListener('scroll',()=>{
  dismiss()
  if(pos||drag||!panel.hidden)return
  clearTimeout(settle);settle=setTimeout(place,100)
 },{passive:true})
 window.addEventListener('resize',place)
 document.fonts?.ready.then(()=>requestAnimationFrame(place))
 window.visualViewport?.addEventListener('resize',place)
 reduced.addEventListener('change',()=>selectMode(mode))
 document.addEventListener('play',e=>{if(e.target.matches('.viewer video')){dock.classList.add('watching');dismiss();neutral()}},true)
 document.addEventListener('pause',()=>dock.classList.remove('watching'),true)
 window.addEventListener('hashchange',()=>dock.classList.remove('watching'))
 selectMode(mode)
}

function diploma(record){
 const draft=!record,example=draft||data.mode!=='live'
 const rays=Array.from({length:48},(_,n)=>'<path d="M60 3v'+(n%2?4:8)+'" transform="rotate('+n*7.5+' 60 60)" />').join('')
 return `<div class="paper-wrap"><div class="award-sheet">
 <div class="award-band"><svg viewBox="0 0 200 720" preserveAspectRatio="none" aria-hidden="true">${Array.from({length:30},(_,n)=>'<path d="M-20 '+(75+n*10)+' C360 '+(220+n*11)+' -190 '+(440+n*7)+' 220 '+(680+n*6)+'"/>').join('')}</svg><span>GRC USTASI</span></div>
 <div class="award-main"><div class="award-letter"><div><img src="/static/grc-akademi-v1/volkan-kilit-sabit.svg" alt=""><b>GRC Ustası</b></div><div>Belge No<b>${draft?'GRC-ÖRNEK':record.ref}</b></div></div>
 <div class="award-center"><div class="award-cap">CERTIFICATE OF COMPLETION</div><div class="award-title">Bitirme Sertifikası</div>
 <h3 class="recipient">Ad Soyad</h3>
 <p><strong>${draft?'GRC Bootcamp':record.title}</strong> programındaki dersleri, vaka çalışmalarını, laboratuvar uygulamalarını ve final değerlendirmesini başarıyla tamamlamıştır.</p></div>
 <div class="award-sign"><div><b>Volkan Güler</b>Program Direktörü · CISA, CISM</div>
 <svg class="award-seal" viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="59" fill="#142f48"/><g stroke="#f2c777" stroke-width="2">${rays}<circle cx="60" cy="60" r="46" fill="none"/><path d="M60 27 Q72 36 87 37 V59 Q86 81 60 94 Q34 81 33 59 V37 Q48 36 60 27" fill="#f2c777"/></g><path d="m46 59 10 10 19-21" stroke="#142f48" stroke-width="6" fill="none"/></svg>
 <div><b>${draft?'GG.AA.YYYY':new Date(record.issued).toLocaleDateString('tr-TR')}</b>Düzenlenme tarihi</div></div>
 <div class="award-mark">${example?'ÖRNEK BELGE · RESMÎ GEÇERLİLİĞİ YOKTUR':'GRC USTASI · PROGRAM TAMAMLAMA BELGESİ'}</div>
 </div></div></div>`
}
