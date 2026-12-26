'use strict'
const by=id=>document.getElementById(id)
let token='', catalogue, busy=false
const money=(n,c)=>new Intl.NumberFormat('en',{style:'currency',currency:c,currencyDisplay:'code'}).format(n/100)
function tag(type,text){
  const el=document.createElement(type)
  el.textContent=text
  return el
}
function action(text,fn){
  const b=tag('button',text)
  b.type='button'
  b.onclick=()=>run(fn)
  return b
}
async function run(fn){
  if(busy)return
  busy=true
  by('notice').textContent=''
  try{await fn()}catch(e){by('notice').textContent=e.message}finally{busy=false}
}
async function api(path,body,headers={},file=false){
  const r=await fetch(path,{method:body===undefined?'GET':'POST',body:body==null?undefined:JSON.stringify(body),
    headers:{...headers,Authorization:'Bearer '+token},cache:'no-store',redirect:'error'})
  if(!r.ok){
    if(r.status===403 && path==='/my-orders')location.reload()
    throw Error(r.status===403?'Access denied. Check your account or grant.':
      r.status===429?'Please wait before trying again.':'Request failed. Check details and refresh your orders before retrying.')
  }
  return file?r:r.json()
}
function field(parent,name,title,spec={}){
  const label=tag('label',title)
  const input=document.createElement(spec.enum?'select':'input')
  if(spec.enum)for(const v of spec.enum)input.add(new Option(v,v))
  else{
    input.type=spec.format==='date'?'date':spec.type==='integer'?'number':'text'
    if(spec.maxLength)input.maxLength=spec.maxLength
    if(spec.minimum)input.min=spec.minimum
    if(spec.maximum)input.max=spec.maximum
  }
  input.name=name
  input.required=name!=='note'
  label.append(input)
  parent.append(label)
  return input
}
function configure(o){
  const form=by('details')
  form.hidden=false
  const instructions=o.summary
    ? o.summary+' Each workbook includes blank and worked XLSX files, a PDF example, instructions and proposed terms. Tested in LibreOffice Calc on Linux.'
    : 'Use letters, numbers and simple punctuation. Document currency does not change the checkout price.'
  form.replaceChildren(tag('h2',o.title),tag('p',instructions))
  const price=field(form,'price','Checkout total',{enum:Object.keys(o.prices)})
  for(const opt of price.options)opt.text=money(o.prices[opt.value],opt.value)
  const format=field(form,'format','File format',{enum:o.formats})
  const fields=Object.entries(o.schema?.properties||{})
  for(const [key,s] of fields){
    if(key==='items')for(let i=1;i<=6;i++)field(form,'item'+i,'Item '+i,s.items)
    else field(form,key,({unit_minor:'Unit price in minor units',currency:'Document currency',note:'Note (optional)'})[key]||key[0].toUpperCase()+key.slice(1),s)
  }
  form.append(tag('button','Review order'))
  const requestKey=crypto.randomUUID().replaceAll('-','')
  form.onsubmit=e=>{
    e.preventDefault()
    const data=new FormData(form), values={}
    for(const [k,s] of fields){
      if(k==='items')values[k]=Array.from({length:6},(_,i)=>data.get('item'+(i+1)))
      else if(data.get(k))values[k]=s.type==='integer'?Number(data.get(k)):data.get(k)
    }
    const currency=price.value, amount=o.prices[currency], fmt=format.value
    if(!confirm(o.title+' · '+fmt.toUpperCase()+' · '+money(amount,currency)+'\nCreate this pending test order?'))return
    run(async()=>{
      const headers={'Idempotency-Key':requestKey,'X-Kind':o.kind,'X-Offer':o.id,'X-Currency':currency,'X-Expected-Amount':String(amount)}
      if(fmt!==o.formats[0])headers['X-Format']=fmt
      await api('/orders',o.schema?values:null,headers)
      form.hidden=true
      form.replaceChildren()
      await refresh()
      by('orders').scrollIntoView()
    })
  }
  form.scrollIntoView()
}
async function download(o,grant){
  const r=await api('/download/'+o.id,grant?undefined:{},grant?{'X-Grant':grant}:{},true)
  const bytes=await r.arrayBuffer()
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('')
  if(digest!==r.headers.get('X-Artifact-SHA256'))throw Error('File integrity check failed. Request support.')
  const url=URL.createObjectURL(new Blob([bytes],{type:r.headers.get('Content-Type')}))
  const a=tag('a','Save')
  a.href=url
  a.download='autoforge-'+o.id+'.'+o.format
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),30000)
  await refresh()
}
async function refresh(){
  const rows=await api('/my-orders')
  const area=by('orders')
  area.replaceChildren()
  if(!rows.length)area.append(tag('p','No orders yet.'))
  for(const o of rows){
    const offer=catalogue.offers.find(x=>x.id===o.offer_id)
    const card=tag('article','')
    card.append(tag('small',o.status),tag('h3',offer?.title||o.offer_id),tag('p',money(o.amount,o.currency)+' · '+(o.format||offer?.formats[0]||'')+' · '+o.id))
    if(o.status==='ready'){
      if(o.automatic)card.append(action('Download once',()=>download(o)))
      else{
        const grant=field(card,'grant','Single-use grant from an operator')
        grant.type='password'
        card.append(action('Download with grant',()=>{if(grant.reportValidity())return download(o,grant.value)}))
      }
    }else if(o.status==='pending'){
      if(!o.checkout&&catalogue.payment_modes.includes(o.currency)){
        const email=field(card,'email','Test checkout email')
        email.type='email'
        card.append(action('Continue to Paystack test',async()=>{
          if(!email.reportValidity())return
          const result=await api('/checkout',{id:o.id,email:email.value})
          location.assign(result.url)
        }))
      }else card.append(tag('p',o.checkout?'Checkout started. Refresh for verification or request support.':'Payment testing is disabled.'))
    }
    const support=tag('details','')
    support.append(tag('summary','Request support'))
    const topic=field(support,'topic','Reason',{enum:catalogue.topics})
    support.append(action('Send request',async()=>{
      await api('/support',{id:o.id,topic:topic.value})
      await refresh()
      by('notice').textContent='Support request recorded.'
    }))
    card.append(support)
    area.append(card)
  }
}
by('login').onsubmit=e=>{
  e.preventDefault()
  run(async()=>{
    const body=Object.fromEntries(new FormData(e.target))
    e.target.reset()
    token=(await api('/login',body)).session
    catalogue=await api('/catalogue')
    await refresh()
    by('login').hidden=true
    by('exit').hidden=by('studio').hidden=false
    for(const o of catalogue.offers){
      const card=tag('article','')
      const button=action('Choose',()=>configure(o))
      button.disabled=catalogue.paused
      card.append(tag('small',o.kind),tag('h3',o.title),tag('p',money(o.prices.USD,'USD')),button)
      if(o.summary)card.insertBefore(tag('p',o.summary),button)
      card.id='offer-'+o.id
      card.insertBefore(tag('p',o.buyer),button)
      card.insertBefore(tag('small',o.formats.join(' / ').toUpperCase()+' · one download'),button)
      const demo=tag('details','')
      demo.append(tag('summary','Worked example and limits'),tag('p',o.example),tag('p',o.scope))
      if(o.summary)demo.append(tag('p','Unzip for blank and worked XLSX files, static PDF, instructions and proposed licence. Tested in LibreOffice Calc on Linux.'))
      for(const [slug,label] of o.previews){
        demo.append(action('Sample PDF · '+label,async()=>{
          const response=await api('/catalogue',undefined,{'X-Preview':slug},true)
          const link=tag('a','Save sample')
          link.href=URL.createObjectURL(await response.blob())
          link.download='sample-'+slug+'.pdf'
          link.click()
          setTimeout(()=>URL.revokeObjectURL(link.href),30000)
        }))
      }
      const bundle=catalogue.offers.find(x=>x.id===o.compare)
      if(bundle){
        const link=tag('a','Compare '+bundle.title+' · '+money(bundle.prices.USD,'USD'))
        link.href='#offer-'+bundle.id
        demo.append(link,tag('p',bundle.summary))
      }
      card.insertBefore(demo,button)
      by('catalogue').append(card)
    }
    if(catalogue.paused)by('notice').textContent='Ordering is paused.'
    setTimeout(()=>location.reload(),900000)
  })
}
by('refresh').onclick=()=>run(refresh)
by('exit').onclick=async()=>{try{await api('/logout',{})}finally{location.reload()}}

window.addEventListener('pagehide',()=>{
  token=''
  by('orders').replaceChildren()
  by('details').replaceChildren()
  by('studio').hidden=true
})
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
