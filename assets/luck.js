// Sampling the waiting time is equivalent to rolling each wish up to the next 5-star.
function simulateHistory(n,pity,guaranteed,streak,runs,random=Math.random,pool="301"){
 const normal=cumulative(waitingTime(0,pool==="302"))
 const first=pity?cumulative(waitingTime(pity,pool==="302")):normal
 const all=new Map(),events=new Map()
 function draw(cdf){
  const u=random()
  let lo=1,hi=cdf.length-1
  while(lo<hi){
   const m=(lo+hi)>>1
   if(u<cdf[m])hi=m
   else lo=m+1
  }
  return lo
 }
 for(let trial=0;trial<runs;trial++){
  let g=guaranteed,l=streak,a=0,e=0
  for(let t=draw(first);t<=n;t+=draw(normal)){
   a++
   if(pool!=="301")continue
   if(g){e++;g=false}
   else if(l===3||random()<.5){e++;l=0}
   else{g=true;l++}
  }
  all.set(a,(all.get(a)||0)+1)
  events.set(e,(events.get(e)||0)+1)
 }
 return {all,events}
}
function compareRolls(hist,actual){
 let less=0,same=0,more=0,sum=0
 for(const [x,c] of hist){
  sum+=x*c
  if(x<actual)less+=c
  else if(x===actual)same+=c
  else more+=c
 }
 const total=less+same+more
 return {less,same,more,total,avg:sum/total}
}
if(typeof importScripts==='function'){
 importScripts('/Wish_atlas/assets/forecast.js')
 self.onmessage=({data})=>self.postMessage(simulateHistory(...data))
}
function setupLuck(data,heroes){
 const get=id=>document.getElementById(id)
 const panel=get('luck'),amount=data.length
 const runs=100000
 let mode='events',job,result,actual
 if(!characterPool){
  mode='all'
  get('mc-events').parentElement.hidden=true
  get('mcLosses').parentElement.hidden=get('mcGuarantee').parentElement.hidden=true
  get('mcPity').max=activePool==='302'?79:89
  const notes=panel.querySelectorAll('details p')
  notes[0].textContent='Сравниваем все выпадения 5★ за то же число молитв на этом баннере, включая повторы.'
  notes[1].textContent='Если начало истории неизвестно, исключи первую серию или задай начальный счётчик.'
 }
 const first=heroes[0]
 const after=get('mcAfter')
 after.disabled=!first||first.pity>=amount
 const number=v=>v.toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2})
 const pct=(n,total)=>n===0?'0%':n===total?'100%':n/total<.0001?'<0,01%':n/total>.9999?'>99,99%':number(n/total*100)+'%'
 function render(){
  if(!result)return
  const hist=result[mode],value=actual[mode]
  const {less,same,more,total,avg}=compareRolls(hist,value)
  put('mcActual',value)
  put('mcMean',number(avg))
  const delta=value-avg
  put('mcDelta',(delta>=.005?'+':'')+number(Math.abs(delta)<.005?0:delta))
  get('mcDelta').style.color=delta<-.005?'#efb3cb':'var(--teal)'
  for(const [id,count] of Object.entries({Less:less,Same:same,More:more})){
   const node=get('mc'+id)
   node.textContent=pct(count,total)
   node.title=pct(count,total)
   get('seg'+id).style.width=count/total*100+'%'
  }
  const chart=get('mcChart')
  chart.replaceChildren()
  const bins=[...hist.keys(),value],low=Math.min(...bins),high=Math.max(...bins)
  const start=Math.max(low,Math.min(value-8,high-16)),end=Math.min(high,start+16)
  const points=[]
  if(start>low)points.push(['<'+start,binsTotal(x=>x<start)])
  for(let i=start;i<=end;i++)points.push([i,hist.get(i)||0])
  if(end<high)points.push(['>'+end,binsTotal(x=>x>end)])
  function binsTotal(test){let n=0;for(const [x,c] of hist)if(test(x))n+=c;return n}
  const max=Math.max(...points.map(x=>x[1]))
  const coords=points.map(([,count],j)=>[(j+.5)*100/points.length,100-count*100/max])
  const poly=coords.map(pair=>pair.join(',')).join(' ')
  chart.style.setProperty('--points',points.length)
  const idx=points.findIndex(([i])=>i===value)
  const pos=coords[idx][0]
  const tint=mode==='events'?'ивентовых 5★':'5★'
  const gradient='<stop stop-color="#91eee3"/><stop offset="'+pos+'%" stop-color="#91eee3"/><stop offset="'+pos+'%" stop-color="#cab0ff"/><stop offset="1" stop-color="#cab0ff"/>'
  chart.innerHTML=`<svg class="nightTrace" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
   <defs>
    <linearGradient id="aster">${gradient}</linearGradient>
    <linearGradient id="haze" x2="0" y2="1"><stop stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient>
    <mask id="fadeHaze"><rect width="100" height="100" fill="url(#haze)"/></mask>
   </defs>
   <polygon points="0,100 ${poly} 100,100" fill="url(#aster)" mask="url(#fadeHaze)" opacity=".32"/>
   <polyline points="${poly}" fill="none" stroke="url(#aster)" stroke-width="1.9" vector-effect="non-scaling-stroke"/>
  </svg>`
  const hint=(num,c)=>num+' '+(mode==='events'&&typeof num==='number'&&num%10===1&&num%100!==11?'ивентовая 5★':mode==='events'&&typeof num==='number'&&[2,3,4].includes(num%10)&&![12,13,14].includes(num%100)?'ивентовые 5★':tint)+'  ·  '+pct(c,total)+' случаев'
  const own=hint(value,same)
  const planet=get('mcActual')
  planet.style.setProperty('--digits',String(value).length)
  const shares=[...panel.querySelectorAll('.shares>div')]
  function pick(k){
   put('mcHint',k===null?own:hint(...points[k]))
   const segment=k===null?-1:k<idx?0:k>idx?2:1
   shares.forEach((s,j)=>s.classList.toggle('peek',j===segment))
  }
  for(const [j,[i,c]] of points.entries()){
   const bar=document.createElement('div')
   bar.className='mcBar '+(j===idx?'mine':j<idx?'under':'over')
   bar.innerHTML='<span></span><i></i><small></small>'
   bar.children[1].style.setProperty('--ratio',c/max)
   bar.lastChild.textContent=i
   if(j===idx)bar.firstChild.textContent='Вы'
   bar.classList.toggle('zero',c===0)
   bar.tabIndex=0
   bar.setAttribute('aria-label',(j===idx?'В журнале. ':'')+hint(i,c))
   bar.onfocus=bar.onpointerdown=()=>pick(j)
   bar.onpointerenter=()=>{
    if(!chart.querySelector(':focus-visible'))pick(j)
   }
   bar.onpointermove=e=>{
    if(e.movementX||e.movementY)pick(j)
   }
   bar.onblur=()=>pick(null)
   bar.onpointerleave=()=>{
    const focused=chart.querySelector('.mcBar:focus-visible')
    pick(focused?[...chart.querySelectorAll('.mcBar')].indexOf(focused):null)
   }
   chart.append(bar)
  }
  pick(null)
  const wrap=chart.parentElement
  const mine=chart.querySelector('.mine')
  wrap.scrollLeft=mine.offsetLeft-wrap.clientWidth/2+mine.offsetWidth/2
  panel.dataset.ready='yes'
 }
 function run(){
  job?.terminate()
  result=null
  delete panel.dataset.ready
  const skip=after.checked?first.pity:0
  const n=amount-skip
  const subset=heroes.slice(after.checked?1:0)
  actual={events:subset.filter(h=>h.kind!=='standard').length,all:subset.length}
  const standardFirst=first?.kind==='standard'
  const g=after.checked?standardFirst:get('mcGuarantee').checked
  const l=after.checked?Number(standardFirst):+get('mcLosses').value
  const p=after.checked?0:Math.max(0,Math.min(+get("mcPity").max,Math.trunc(+get('mcPity').value||0)))
  get('mcPity').value=p
  get('mcCustom').hidden=after.checked
  put('mcScope',digits(n)+' '+(n%100>=11&&n%100<=14?'молитв':['молитв','молитва','молитвы','молитвы','молитвы'][n%10]||'молитв'))
  put('mcStatus','Идёт расчёт…')
  get('mcStatus').hidden=false;get('mcReport').hidden=true
  const options=[n,p,g,l,runs,undefined,activePool]
  const done=r=>{
   result=r
   get('mcReport').hidden=false
   get('mcStatus').hidden=true
   render()
  }
  try{
   job=new Worker('/Wish_atlas/assets/luck.js')
   job.onmessage=e=>{job.terminate();done(e.data)}
   job.onerror=()=>{job.terminate();put('mcStatus','Ошибка расчёта. Перезапусти приложение.')}
   job.postMessage(options)
  }catch{done(simulateHistory(...options))}
 }
 for(const id of ['events','all'])get('mc-'+id).onclick=()=>{
  mode=id
  for(const m of ['events','all'])get('mc-'+m).setAttribute('aria-pressed',m===id)
  render()
 }
 get('mcRun').onclick=run
 for(const id of ['mcAfter','mcPity','mcGuarantee','mcLosses'])get(id).onchange=run
 run()
}
