// D1 is authoritative. No OCI actuator, customer data or Google credentials.
const STOP = Date.parse("2027-01-01T00:00:00Z") / 1000
const bytes = s => new TextEncoder().encode(s)
const decode = s => Uint8Array.from(atob(s), c=>c.charCodeAt(0))
const hash = x => typeof x==="string" && /^[a-f0-9]{64}$/.test(x)
function require(ok) { if (!ok) throw Error("denied") }
async function open(envelope, key) {
  require(typeof envelope.body==="string" && typeof envelope.signature==="string")
  const k = await crypto.subtle.importKey("raw",decode(key),"Ed25519",false,["verify"])
  require(await crypto.subtle.verify("Ed25519",k,decode(envelope.signature),bytes(envelope.body)))
  return JSON.parse(envelope.body)
}
async function sign(data, key) {
  const k=await crypto.subtle.importKey("pkcs8",decode(key),"Ed25519",false,["sign"])
  const body=JSON.stringify(data)
  const sig=await crypto.subtle.sign("Ed25519",k,bytes(body))
  return Response.json({body, signature:btoa(String.fromCharCode(...new Uint8Array(sig)))},
                       {headers:{"Cache-Control":"no-store"}})
}
export async function receive(request,env,now) {
  require(request.method==="POST" && new URL(request.url).pathname==="/pulse")
  const size=Number(request.headers.get("content-length"))
  require(size>0 && size<=4096)
  const m=await open(await request.json(),env.HOST_PUBLIC)
  require(hash(m.host) && m.host===env.HOST && Number.isSafeInteger(m.seq) &&
          Math.abs(Math.floor(m.seq/1000000)-now)<=30)
  if(m.mode==="stop"){
    await env.DB.prepare("UPDATE guard SET stopped=?,reason='host stop' WHERE id=1 AND stopped=0 AND seq<?")
      .bind(now,m.seq).run()
    return new Response(null,{status:204})
  }
  const a=await open(m.approval,env.OWNER_PUBLIC)
  require(m.mode==="running" && a.mode==="trial-only" && a.host===m.host &&
          a.currency==="EUR" && a.unupgraded===true && a.stop===STOP && hash(a.snapshot) &&
          [a.verified,a.deadline,m.backup].every(Number.isSafeInteger) &&
          a.verified<=now && a.deadline<=Math.min(STOP,a.verified+86400) &&
          now+1800<a.deadline && m.backup<=now && m.backup>now-86400+120 && hash(m.digest))
  // One conditional write, including audit triggers. Reject stale state even if Cron missed a run.
  const r=await env.DB.prepare(`UPDATE guard SET seq=?,seen=?,approved=?,deadline=?,snapshot=?,
      backup=?,digest=?,reason='private trial'
    WHERE id=1 AND stopped=0 AND seq<? AND seen<=? AND cron BETWEEN ? AND ?
    AND (seen=0 OR (seen>? AND deadline>? AND backup>?))
    AND (approved<? OR (approved=? AND snapshot=? AND deadline=?))
    AND (backup<? OR (backup=? AND digest=?)) RETURNING seq`)
    .bind(m.seq,now,a.verified,a.deadline,a.snapshot,m.backup,m.digest,m.seq,now,now-240,now,
          now-300,now+1800,now-86400,a.verified,a.verified,a.snapshot,a.deadline,
          m.backup,m.backup,m.digest).first()
  require(r?.seq===m.seq)
  return sign({host:m.host,seq:m.seq,issued:now,expires:Math.min(now+120,a.deadline-1800),
               deadline:a.deadline,snapshot:a.snapshot},env.SIGNING_KEY)
}
export async function tick(db,now) {
  await db.batch([
    db.prepare("UPDATE guard SET cron=? WHERE id=1 AND cron<=?").bind(now,now),
    db.prepare(`UPDATE guard SET stopped=?,reason=CASE WHEN deadline<=? THEN 'funding'
        WHEN backup<=? THEN 'backup' ELSE 'heartbeat' END
        WHERE id=1 AND stopped=0 AND seen>0 AND (seen<=? OR deadline<=? OR backup<=?)`)
      .bind(now,now+1800,now-86400,now-300,now+1800,now-86400),
    db.prepare("DELETE FROM events WHERE id IN (SELECT id FROM events WHERE at<? ORDER BY at LIMIT 100)").bind(now-604800)
  ])
}
export default {
  async fetch(req,env) {
    try {return await receive(req,env,Math.floor(Date.now()/1000))}
    catch {return new Response(null,{status:403})}
  },
  async scheduled(event,env) {await tick(env.DB,Math.floor(Date.now()/1000))}
}
