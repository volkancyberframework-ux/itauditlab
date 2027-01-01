function theme(value){document.documentElement.dataset.theme=value}
theme(localStorage.getItem('grc-community-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'))
window.addEventListener('storage',e=>{if(e.key==='grc-community-theme')theme(e.newValue)})
document.addEventListener('click',e=>{
 if(!e.target.closest('.theme'))return
 let v=document.documentElement.dataset.theme==='dark'?'light':'dark'
 localStorage.setItem('grc-community-theme',v);theme(v)
})
