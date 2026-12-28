const el = id => document.getElementById(id)
let token = '', epoch = 0, timer
async function api(url, method='GET', headers={},body) {
  const res = await fetch(url,{method,body,headers:{...headers,Authorization:'Bearer '+token}})
  if (!res.ok) throw Error(res.status===403?'Access denied. Check your token.':'Request failed. Refresh and check the order.')
  return res.json()
}
function node(tag, text) {
  const n = document.createElement(tag)
  n.textContent = text
  return n
}
function hostingPanel(owner, data) {
  el('hosting').hidden=!owner
  const facts=el('hostingFacts')
  facts.replaceChildren()
  if(!owner || !data)return
  const unit=['EUR','USD'].includes(data.currency)?data.currency:null
  const state=el('funding')
  state.textContent=(data.funding??'Unknown')+' · '+(data.phase??'Unknown')
  state.className=data.phase==='run'?'ok':['warning','hold','unknown'].includes(data.phase)?'warn':'danger'
  for(const [key,label] of Object.entries({
    reason:'Policy',operation:'Operating mode',shape:'Oracle shape',account:'Account',currency:'Hosting currency',balance:'Verified balance',
    reliability:'Billing evidence',billing_age_minutes:'Snapshot age · minutes',hourly:'Estimated per hour',
    daily:'Estimated per day',reserve:'Reserve',remaining_hours:'Trial hours remaining',expires:'Trial expires',
    exhaustion:'Estimated depletion',remaining_runtime_minutes:'Minutes until drain',shutdown:'Stop by',power:'OCI safeguard',backup:'Encrypted backup',
    migration:'Migration readiness',security:'Security gate',scheduler:'Offline scheduler',worker:'Production worker',
    disk:'Disk used %',memory:'Memory used %',cpu:'CPU busy %',payments:'Payments'
  })) {
    let value=data[key]
    if(['balance','hourly','daily','reserve'].includes(key)){
      value=unit && value!=null ? unit+' '+value : null
    }
    facts.append(node('dt',label),node('dd',value??'Unknown'))
  }
  el('stopHost').hidden=data.funding!=='oci-trial'
  el('stopHost').onclick=async()=>{
    if(!confirm('Pause, revoke sessions and request permanent application shutdown? Check Oracle separately.'))return
    try {
      await api('/hosting-stop','POST',{},JSON.stringify({confirm:'STOP'}))
      alert('Stop requested. Verify Oracle power state and backup independently.')
      location.reload()
    } catch(err){el('message').textContent='Request unconfirmed. Use the emergency runbook.'}
  }
}
function render({hosting,orders,offers,operator,health,reports,restricted,owner,paused}) {
  hostingPanel(owner,hosting)
  el('payments').hidden=!owner
  if(owner){
    const config=reports.Configuration[0]
    const active=config.paystack==='Test window'
    el('paymentStatus').textContent='Test checkout · '+config.paystack+
      (config.test_available?' · Timed approval installed':' · No valid host approval')
    const button=el('windowButton')
    button.textContent=active?'Close test window':'Allow authorized USD test window'
    button.disabled=!config.test_available && !active
    button.onclick=async()=>{
      if(!active && !confirm('Confirm merchant approval, USD eligibility and separate owner authorization for testing.'))return
      try{
        await api('/payment-window','POST',{},JSON.stringify({allow:!active}))
        await refresh()
      }catch(err){el('message').textContent=err.message}
    }
    const cases=el('cases')
    cases.replaceChildren()
    for(const entry of reports['Payment cases'].filter(c=>!c.outcome)){
      const line=node('p',entry.topic+' · '+(entry.oid||'Unmatched')+' · '+entry.received+' UTC ')
      const review=node('button','Review case')
      review.onclick=async()=>{
        const order=entry.oid||prompt('Enter verified order ID or leave blank for an unrelated transaction.')
        if(order===null)return
        const outcome=prompt('Type refunded, lost or cleared after independent review. Use unrelated only for an unmatched external transaction.')
        if(!outcome||!confirm('Record '+outcome+' for '+(order||'unrelated case')+'? This cannot be undone here.'))return
        try{
          await api('/payment-case','POST',{},JSON.stringify({case:entry.id,order,outcome}))
          await refresh()
        }catch(err){el('message').textContent=err.message}
      }
      line.append(review)
      cases.append(line)
    }
  }
  el('pause').hidden=!owner
  el("policy").hidden=!owner
  if(owner){
    const rules=el("rules")
    rules.replaceChildren()
    for(const o of offers.filter(o=>!["p1","s1"].includes(o.id))){
      const name="auto."+o.id
      const enabled=reports.Controls.some(c=>c.name===name && c.value==="1")
      const btn=node("button",enabled?"Require manual approval":"Enable automatic delivery")
      btn.onclick=async()=>{
        if(!confirm(btn.textContent+" for "+o.title+"?"))return
        try{await api("/controls","POST",{},JSON.stringify({name,value:!enabled}));await refresh()}
        catch(err){el("message").textContent=err.message}
      }
      const line=node("div",o.title+" · "+(enabled?"Automatic":"Manual"))
      line.className="row"
      line.append(btn)
      const listed=o.enabled===true
      btn.disabled=!listed
      const intake=node("button",listed?"Hold offer":"Approve private intake")
      intake.onclick=async()=>{
        if(!confirm(intake.textContent+" for "+o.title+"?"))return
        try{await api("/controls","POST",{},JSON.stringify({name:"offer."+o.id,value:!listed}));await refresh()}
        catch(err){el("message").textContent=err.message}
      }
      line.append(intake)
      rules.append(line)
    }
  }
  el('pause').textContent=paused?'Resume operations':'Pause operations'
  el('pause').onclick=async()=>{
    try{
      await api('/controls','POST',{},JSON.stringify({name:'paused',value:!paused}))
      refresh()
    }catch(err){el('message').textContent=err.message}
  }
  reports.Catalogue=offers
  const view=el('view')
  if(view.options.length===1)for(const key of Object.keys(reports))view.add(new Option(key,key))
  view.onchange=()=>{
    const rows=reports[view.value]
    el('orderView').hidden=!!rows
    el('records').hidden=!rows
    if(!rows)return
    const table=node('table','')
    if(rows.length) {
      const headings=Object.keys(rows[0])
      const header=node('tr','')
      header.append(...headings.map(h=>node('th',h.replaceAll('_',' '))))
      table.append(header)
      for(const row of rows){
        const tr=node('tr','')
        tr.append(...headings.map(h=>node('td',row[h]??'—')))
        table.append(tr)
      }
    }
    el('records').replaceChildren(rows.length?table:node('p','No records yet.'))
  }
  view.onchange()
  offers=offers.filter(o=>o.kind==='product'||o.id==='s1')
  el('login').hidden = true
  el('panel').hidden = el('exit').hidden = false
  el('role').textContent = operator ? 'OPERATOR' : 'READ ONLY'
  el('controls').hidden = !operator || restricted
  el('stats').replaceChildren()
  for(const [name,value] of Object.entries({Orders:orders.length,Queued:health.queue,'Needs review':health.failed,Alerts:health.urgent,Worker:health.worker?'Online':'Offline'})){
    const card = document.createElement('article')
    card.append(node('small',name),node('strong',value))
    el('stats').append(card)
  }
  const choice = el('offers').value
  el('offers').replaceChildren(...offers.map(o=>new Option(o.title+' · '+o.kind,JSON.stringify([o.kind,o.id]))))
  if(choice) el('offers').value=choice
  el('empty').hidden=orders.length>0
  el('orders').replaceChildren()
  for(const o of orders){
    const tr=node('tr',''), status=node('span',o.status), cell=node('td',''), action=node('td','')
    status.className=o.status
    cell.append(status)
    const id=node('td',o.id.slice(0,10))
    id.title=o.id
    tr.append(id,node('td',o.kind+' / '+o.offer_id),cell,node('td',o.currency?o.verified_minor_units+' '+o.currency+' minor units':'—'),node('td',o.attempts??'—'),action)
    if(operator && restricted && reports.Configuration[0].paystack==='Test window' && o.status==='pending'){
      const reconcile=node('button','Verify payment')
      reconcile.onclick=async()=>{
        try{
          await api('/reconcile','POST',{},JSON.stringify({id:o.id}))
          await refresh()
        }catch(err){el('message').textContent='Payment remains unverified. Review the provider record.'}
      }
      action.append(reconcile)
    }
    if(operator && ['ready','exception','delivered'].includes(o.status)){
      const ready=o.status==='ready'
      const delivered=o.status==='delivered'
      const btn=node('button',ready?'Approve':delivered?'Reopen':'Retry')
      btn.onclick=()=>act(btn,(ready?'/approve/':delivered?'/recover/':'/retry/')+o.id)
      action.append(btn)
    }
    el('orders').append(tr)
  }
}
async function refresh(){
  const current=++epoch
  clearTimeout(timer)
  try {
    const data=await api('/overview')
    if(current!==epoch)return
    render(data)
    el('message').textContent=''
    timer=setTimeout(refresh,10000)
  } catch(err){if(current===epoch){if(!el('panel').hidden&&err.message.startsWith('Access denied'))location.reload();else el('message').textContent=err.message}}
}
async function act(btn,url,headers){
  btn.disabled=true
  const session=token
  try{
    const data=await api(url,'POST',headers)
    if(session!==token)return
    if(data.token){
      el('result').value=data.token
      el('grant').hidden=false
    }
    await refresh()
  }catch(err){el('message').textContent=err.message}
  finally{btn.disabled=false}
}
el('login').onsubmit=async e=>{
  e.preventDefault()
  const login=el('name').value, password=el('token').value, code=el('code').value
  token=login?'':password
  el('token').value=''
  el('code').value=''
  try{
    token=(login ? await api('/login','POST',{},JSON.stringify({login,password,code})) : await api('/session','POST')).session
    refresh()
  }catch(err){token='';el('message').textContent=err.message}
}
el('exit').onclick=async()=>{
  epoch++
  clearTimeout(timer)
  try{await api('/logout','POST')}finally{token='';location.reload()}
}
el('refresh').onclick=refresh
el('create').onclick=()=>{
  const [kind,id]=JSON.parse(el('offers').value)
  act(el('create'),'/simulate',{'X-Kind':kind,'X-Offer':id})
}
