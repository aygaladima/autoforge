// Test-only clock inside local workerd. No account or network integration.
import assert from "node:assert/strict"
import {generateKeyPairSync, sign, verify} from "node:crypto"
import {createRequire} from "node:module"
import {mkdtempSync, readFileSync, rmSync} from "node:fs"
import {tmpdir} from "node:os"
import {tick, receive} from "./worker.mjs"
const {Miniflare,convertV4MiniflareOptions}=createRequire(import.meta.url)("miniflare")
const read=name=>readFileSync(new URL(name,import.meta.url),"utf8")
const pair=()=>generateKeyPairSync("ed25519")
const hostKey=pair(), owner=pair(), guard=pair()
const raw=k=>k.publicKey.export({type:"spki",format:"der"}).subarray(-32).toString("base64")
const host="a".repeat(64), stop=Date.parse("2027-01-01Z")/1000, now=stop-200000
const bindings={HOST:host,HOST_PUBLIC:raw(hostKey),OWNER_PUBLIC:raw(owner),
                SIGNING_KEY:guard.privateKey.export({type:"pkcs8",format:"der"}).toString("base64")}
const dir=mkdtempSync(tmpdir()+"/guardian-")
const start=()=>new Miniflare(convertV4MiniflareOptions({modules:true,script:"Date.now=()=>"+now+"000;\n"+read("worker.mjs"),
    bindings,compatibilityDate:"2026-01-15",d1Databases:["DB"],resourcePersistencePath:dir,host:"127.0.0.1"}))
function seal(obj,key){
  const body=JSON.stringify(obj)
  return {body,signature:sign(null,Buffer.from(body),key.privateKey).toString("base64")}
}
const auth={mode:"trial-only",host,currency:"EUR",unupgraded:true,stop,verified:now-60,
            deadline:now+80000,snapshot:"b".repeat(64)}
let seq=now*1000000
function pulse(a=auth,params={},key=hostKey){
  const msg={host,seq:++seq,mode:"running",backup:now-10,digest:"c".repeat(64),approval:seal(a,owner),...params}
  return JSON.stringify(seal(msg,key))
}
let mf=start()
const call=body=>mf.dispatchFetch("https://local/pulse",{method:"POST",body})
const check=async(body,status)=>{const r=await call(body);assert.equal(r.status,status);return r}
try {
  let db=await mf.getD1Database("DB")
  for(const sql of read("migrations/0001_guard.sql").trim().split(/;\n(?=CREATE|INSERT INTO guard)/)){
    await db.prepare(sql).run()
  }
  await check(pulse(),403)
  await (await mf.getWorker()).scheduled()
  const first=pulse()
  const res=await (await check(first,200)).json()
  assert(verify(null,Buffer.from(res.body),guard.publicKey,Buffer.from(res.signature,"base64")))
  assert.equal(JSON.parse(res.body).expires,now+120)
  await mf.dispose()
  mf=start()
  db=await mf.getD1Database("DB")
  await check(first,403)
  await check(pulse(auth,{},owner),403)
  for(const edit of [{unupgraded:false},{currency:"USD"},{deadline:now+1800},{stop:stop+1},
      {verified:now+1},{deadline:now+86401},{snapshot:"f".repeat(64)}]){
    await check(pulse({...auth,...edit}),403)
  }
  for(const edit of [{backup:now-86400},{host:"d".repeat(64)},{mode:"START"},{approval:seal(auth,hostKey)}]){
    await check(pulse(auth,edit),403)
  }
  const renewal={...auth,verified:now,deadline:now+86400,snapshot:"d".repeat(64)}
  const same=pulse(renewal)
  assert.deepEqual((await Promise.all([call(same),call(same)])).map(r=>r.status).sort(),[200,403])
  await check(pulse(),403)
  assert.equal(await db.prepare("SELECT count(*) AS n FROM events").first("n"),5)
  const req=new Request("https://local/pulse",{method:"POST",body:pulse(renewal)})
  req.headers.set("content-length",String((await req.clone().text()).length))
  await assert.rejects(receive(req,{...bindings,DB:{prepare(){throw Error("quota")}}},now),/quota/)
  await db.prepare("UPDATE guard SET cron=?").bind(now-241).run()
  await check(pulse(renewal),403)
  await tick(db,now)
  await check(pulse(renewal),200)
  await tick(db,now+300)
  assert.equal(await db.prepare("SELECT reason FROM guard").first("reason"),"heartbeat")
  await check(pulse(renewal),403)
  // Isolated failure fixtures. Production never resets a suspension.
  for(const [column,value,reason] of [["deadline",now+1800,"funding"],["backup",now-86400,"backup"]]){
    await db.prepare("UPDATE guard SET stopped=0,cron=?,deadline=?,backup=?").bind(now,now+4000,now).run()
    await db.prepare("UPDATE guard SET "+column+"=?").bind(value).run()
    await tick(db,now)
    assert.equal(await db.prepare("SELECT reason FROM guard").first("reason"),reason)
  }
  await db.prepare("UPDATE guard SET stopped=0").run()
  await check(pulse(auth,{mode:"stop"}),204)
  assert.equal(await db.prepare("SELECT reason FROM guard").first("reason"),"host stop")
  await tick(db,now+700000)
  assert.equal(await db.prepare("SELECT count(*) AS n FROM events").first("n"),0)
  console.log("PASS workerd + D1, signatures, replay after restart, renewal, quota, shutdown and retention")
} finally {await mf.dispose();rmSync(dir,{recursive:true,force:true})}
