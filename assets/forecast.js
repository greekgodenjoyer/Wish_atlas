// First arrival times, measured in additional wishes. Index zero means no wishes spent.
function waitingTime(pity,weapon=false){
 const cap=weapon?80:90
 const law=[0]
 let alive=1
 for(let i=pity+1;i<=cap;i++){
  const rate=i===cap?1:weapon?Math.min(1,.007+.07*Math.max(0,i-62)):Math.min(1,.006+.06*Math.max(0,i-73))
  law.push(alive*rate)
  alive*=1-rate
 }
 return law
}
function convolve(a,b){
 const c=new Float64Array(a.length+b.length-1)
 for(let i=0;i<a.length;i++)if(a[i])
  for(let j=1;j<b.length;j++)c[i+j]+=a[i]*b[j]
 return c
}
function cumulative(law){
 const c=new Float64Array(law.length)
 for(let i=1;i<c.length;i++)c[i]=Math.min(1-Number.EPSILON,c[i-1]+law[i])
 c[c.length-1]=1
 return c
}
function forecast(pity,guaranteed,losses,copies,mode='auto'){
 const base=waitingTime(0), first=waitingTime(pity)
 // State after receiving an event character: loss streak -> time distribution.
 let states=new Map([[Math.min(losses,3),[1]]])
 for(let k=0;k<copies;k++){
  const next=new Map()
  function add(streak,law,weight){
   if(weight<=0)return
   let buf=next.get(streak)
   if(!buf||buf.length<law.length){
    const longer=new Float64Array(law.length)
    if(buf)longer.set(buf)
    next.set(streak,buf=longer)
   }
   for(let i=0;i<law.length;i++)buf[i]+=law[i]*weight
  }
  for(const [streak,law] of states){
   const arrival=convolve(law,k?base:first)
   const forced=k===0&&(mode==='1'||(mode==='auto'&&guaranteed))
   const rate=k===0&&mode!=='auto'?Number(mode):forced||streak===3?1:.5
   add(forced?streak:0,arrival,rate)
   // The second 5-star after a loss is guaranteed and leaves the streak intact.
   if(rate<1)add(Math.min(3,streak+1),convolve(arrival,base),1-rate)
  }
  states=next
 }
 const mass=new Float64Array(Math.max(...Array.from(states.values(),a=>a.length)))
 for(const law of states.values())law.forEach((v,i)=>mass[i]+=v)
 return {target:cumulative(mass),any:cumulative(first),limit:mass.length-1}
}
function at(c,n){return c[Math.min(n,c.length-1)]}
function percent(v){
 if(v===0)return '0%'
 if(v>=1)return '100%'
 if(v>.9999)return '>99,99%'
 if(v<.0001)return '<0,01%'
 return (100*v).toFixed(2).replace('.',',')+'%'
}
function digits(n){return n.toLocaleString('ru-RU')}
function planner({pity,g,lost,forms,historyHeroes}){
 const value=el('funds'),slider=el('slider'),goal=el('goal'),owned=el('owned'),unit=el('unit')
 let selected=null,cache=null,curveMax=0,thresholds=[]
 let n=30,rest=0,model,scale=90,required=1,range=180,previous
 const hard=90-pity,soft=Math.max(1,74-pity)
 const plural=num=>num+' '+forms(num,'молитва','молитвы','молитв')
 function chart(){
  const max=scale, x=i=>100*i/max
  const plot=el('plot')
  if(cache!==model||curveMax!==max){
   const lines=[]
   for(let i=0;i<=max;i++)lines.push(x(i).toFixed(3)+','+(100-100*at(model.target,i)).toFixed(5))
   const path='M'+lines.join(' L')
   el('area').setAttribute('d',path+' L100,100 L0,100 Z')
   el('curve').setAttribute('d',path)
   el('soft').style.left=x(soft)+'%'
   el('soft').style.width=x(hard-soft)+'%'
   el('hard').style.left=x(hard)+'%'
   el('hard').title='Первая 5★ не позднее '+hard+'-й молитвы'
   cache=model;curveMax=max
  }
  plot.style.setProperty('--cursor',x(n)+'%')
  plot.style.setProperty('--height',100*at(model.target,n)+'%')
  put('axisEnd','+'+max)
  put('axisMid','+'+Math.round(max/2))
  put('axisStart','Сейчас')
  put('softNote',pity>=73?'Шанс уже повышен':'Рост шанса с +'+soft)
  put('hardNote','Гарант 5★ · +'+hard)
  put('marker','+'+n)
  el('marker').style.transform='translateX('+(x(n)>90?-95:x(n)<10?-5:-50)+'%)'
  plot.setAttribute('aria-label','Шанс достичь цели за '+n+' молитв — '+percent(at(model.target,n)))
 }
 function update(editing=false){
  const multiplier=+unit.value
  put('bpUnits',multiplier===1?'Молитвы':'Примогемы')
  for(const {button,amount} of thresholds){
   button.querySelector('b').textContent=digits(amount*multiplier)
   button.classList.toggle('reached',n>=amount)
   button.classList.toggle('chosen',n===amount)
  }
  if(selected)put('planNote',selected.total>=7?'Уже C6 по журналу · свой сценарий':+owned.value===selected.total?(selected.total?'По журналу · '+level(selected.total):'В журнале пока нет'):'Свой сценарий · '+owned.selectedOptions[0].text)
  put('probLabel','Шанс на C'+(+goal.value-1)+' за '+plural(n))
  el('budget').hidden=multiplier===1
  el('gems').hidden=multiplier===160&&!rest
  value.max=range*multiplier+(multiplier-1)
  if(!editing)value.value=n*multiplier+(multiplier===160?rest:0)
  slider.max=range;slider.value=n
  slider.style.setProperty('--n',100*n/range+'%')
  el('minus').disabled=n===0
  for(const b of document.querySelectorAll('[data-add]'))b.disabled=n===range
  const v=at(model.target,n)
  put('chance',percent(v))
  if(previous!==v&&previous!==undefined&&!reduceMotion()&&!el('chance').getAnimations().length)el('chance').animate([{opacity:.55,transform:'translateY(2px)'},{opacity:1,transform:'none'}],{duration:190})
  previous=v
  put('any','Любая 5★ · '+percent(at(model.any,n)))
  put('gems',multiplier===160?'Остаток · '+rest:digits(n*160)+' примогемов')
  put('budget',plural(n))
  put('guarantee',n===model.limit?'Ровно на гарант':n>model.limit?'В запасе '+plural(n-model.limit):'До гаранта ещё '+plural(model.limit-n))
  el('guarantee').classList.toggle('enough',n>=model.limit)
  const track=document.createElement('span')
  track.className='budgetTrack'
  track.innerHTML='<i></i>'
  track.title='Бюджет на цель · '+digits(n)+' из '+digits(model.limit)
  track.firstChild.style.width=Math.min(100,100*n/Math.max(1,model.limit))+'%'
  el('guarantee').append(track)
  put('need','Нужно копий · '+required)
  const nextScale=Math.min(range,Math.max(10,Math.ceil(Math.max(n,model.limit)/10)*10))
  remember(setting('plan'),{name:selected?.name,n,rest,unit:unit.value,mode:el('mode').value,owned:+owned.value,goal:+goal.value,follow:!!selected&&+owned.value===Math.min(6,selected.total)})
  scale=nextScale
  chart()
 }
 const stars=document.createElement('div')
 stars.id='goalStars'
 stars.setAttribute('role','group')
 stars.setAttribute('aria-label','Целевое созвездие')
 goal.closest('.conditions').append(stars)
 for(const option of goal.options){
  const b=document.createElement('button')
  b.type='button';b.textContent=option.textContent
  b.onclick=()=>{goal.value=option.value;goal.dispatchEvent(new Event('change'))}
  stars.append(b)
 }
 function rebuild(){
  for(const opt of goal.options)opt.disabled=+opt.value<=+owned.value
  if(+goal.value<=+owned.value)goal.value=String(+owned.value+1)
  required=+goal.value-(+owned.value)
  Array.from(stars.children).forEach((b,i)=>{
   b.disabled=goal.options[i].disabled
   b.setAttribute('aria-pressed',goal.options[i].selected)
  })
  model=forecast(pity,g,lost.length,required,el('mode').value)
  thresholds=[]
  el('thresholds').replaceChildren()
  for(const target of [.5,.75,.9,1]){
   const amount=target===1?model.limit:model.target.findIndex(p=>p>=target)
   const button=document.createElement('button')
   button.type='button'
   button.innerHTML='<span>'+Math.round(target*100)+'%</span><b></b>'
   button.title='Установить бюджет · '+plural(amount)+' · '+digits(amount*160)+' примогемов'
   button.onclick=()=>{rest=0;setN(amount)}
   thresholds.push({amount,button})
   el('thresholds').append(button)
  }
  range=Math.max(180*required,n)
  update()
 }
 function setN(v){n=Math.min(range,Math.max(0,v));update()}
 value.oninput=()=>{
  if(value.value==='')return
  const amount=Math.min(+value.max,Math.max(0,Math.floor(+value.value||0)))
  if(+value.value!==amount)value.value=amount
  n=Math.floor(amount/+unit.value)
  if(+unit.value===160)rest=amount%160
  update(true)
 }
 value.onchange=()=>{if(value.value===''){n=rest=0}update()}
 unit.onchange=()=>update()
 slider.oninput=()=>setN(+slider.value)
 el('minus').onclick=()=>setN(n-1)
 for(const b of document.querySelectorAll('[data-add]'))b.onclick=()=>setN(n+Number(b.dataset.add))
 el('resetPlan').onclick=()=>{rest=0;setN(0)}
 goal.onchange=owned.onchange=el('mode').onchange=rebuild
 const plot=el('plot'),tip=el('tip')
 el('freePlan').onclick=()=>{
  selected=null
  setPlanArt()
  owned.value='0';goal.value='1'
  rebuild()
 }
 function local(e){
  const r=plot.getBoundingClientRect()
  return Math.min(scale,Math.max(0,Math.round(scale*(e.clientX-r.left)/r.width)))
 }
 plot.onpointermove=e=>{
  const i=local(e)
  tip.hidden=false
  tip.textContent='+'+i+' · '+percent(at(model.target,i))
  tip.style.left=Math.max(21,Math.min(79,100*i/scale))+'%'
 }
 plot.onpointerleave=()=>tip.hidden=true
 plot.onclick=e=>{setN(local(e));tip.hidden=true}
 const saved=preference(setting('plan'),{})
 if(Number.isInteger(saved.n)&&saved.n>=0&&saved.n<=1260)n=saved.n
 if(Number.isInteger(saved.rest)&&saved.rest>=0&&saved.rest<160)rest=saved.rest
 if(saved.unit==='160')unit.value='160'
 if([...el('mode').options].some(o=>o.value===saved.mode))el('mode').value=saved.mode
 if(typeof saved.name==='string'&&Object.hasOwn(art,saved.name)&&profiles[art[saved.name]]&&!standard.includes(saved.name)){
  selected={name:saved.name,total:historyHeroes.filter(h=>h.w.name===saved.name).length}
 }
 setPlanArt(selected?.name)
 if(Number.isInteger(saved.owned)&&saved.owned>=0&&saved.owned<=6)owned.value=String(saved.owned)
 if(selected&&saved.follow)owned.value=String(Math.min(6,selected.total))
 if(Number.isInteger(saved.goal)&&saved.goal>=1&&saved.goal<=7)goal.value=String(saved.goal)
 rebuild()
 return function plan(name,total){
  selected={name,total}
  setPlanArt(name)
  owned.value=String(Math.min(total,6));goal.value=String(Math.min(total+1,7))
  el('mode').value='auto'
  rebuild()
 }
}
