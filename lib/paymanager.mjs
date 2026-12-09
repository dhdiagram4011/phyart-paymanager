import { randomUUID } from 'node:crypto';

const allowedOrigins = new Set(['https://subscribe.phyart.info','https://paymanager.phyart.info']);
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
class ApiError extends Error { constructor(status,detail){super(detail);this.status=status;} }
const fail=(status,detail)=>{throw new ApiError(status,detail)};
const invalid=()=>fail(422,'입력값이 올바르지 않습니다.');
function env(k){const value=process.env[k];if(!value)fail(503,'서버 환경변수 설정이 필요합니다.');return value;}
function supabaseUrl(){return env('SUPABASE_URL').replace(/\/+$/,'');}
async function db(method,table,params={},body){
  const key=env('SUPABASE_SERVICE_ROLE_KEY');
  const url=new URL(`${supabaseUrl()}/rest/v1/${table}`);for(const [k,v] of Object.entries(params))url.searchParams.set(k,v);
  try{const r=await fetch(url,{method,headers:{apikey:key,Authorization:'Bearer '+key,Prefer:'return=representation','Content-Type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)}),signal:AbortSignal.timeout(8000)});if(!r.ok)throw Error();return await r.json();}catch{fail(503,'상품 데이터베이스 연결 오류');}
}
async function verifiedUser(req,passkeyRequired){
  const token=/^Bearer\s+([^\s]+)$/i.exec(req.headers.get('authorization')||'')?.[1];if(!token)fail(401,'인증이 필요합니다.');
  const key=env('SUPABASE_ANON_KEY'); const url=supabaseUrl()+'/auth/v1/user';
  let r;try{r=await fetch(url,{headers:{apikey:key,Authorization:'Bearer '+token},signal:AbortSignal.timeout(8000)});}catch{fail(503,'인증 서버 연결 오류');}
  if(r.status===429||r.status>=500)fail(503,'인증 서버 연결 오류');if(!r.ok)fail(401,'유효하지 않은 세션입니다.');
  let user,claims;try{user=await r.json();claims=JSON.parse(Buffer.from(token.split('.')[1],'base64url').toString('utf8'));if(!UUID.test(user.id)||claims.sub!==user.id)throw Error();}catch{fail(401,'인증 정보 오류');}
  const rows=await db('GET','phyart_paymanager_admins',{user_id:'eq.'+user.id,enabled:'eq.true',select:'user_id'});
  if(!Array.isArray(rows)||!rows.length)fail(403,'관리자 권한이 없습니다.');
  // Token signature, expiration and identity are validated by Supabase before reading AMR.
  if(passkeyRequired&&(!Array.isArray(claims.amr)||!claims.amr.some(x=>x?.method==='passkey')))fail(403,'Passkey로 다시 로그인해 주세요.');
  return user;
}
function object(v,keys){if(!v||typeof v!=='object'||Array.isArray(v)||Object.keys(v).some(k=>!keys.includes(k)))invalid();return v;}
function integer(v,min,max){if(!Number.isSafeInteger(v)||v<min||v>max)invalid();return v;}
function uuid(v){if(typeof v!=='string'||!UUID.test(v))invalid();return v.toLowerCase();}
function list(v,max){if(!Array.isArray(v)||v.length>max)invalid();return v;}
function mode(v){if(!['single','multiple'].includes(v))invalid();return v;}
function period(v){object(v,['mm','days']);return {mm:integer(v.mm,1,120),days:integer(v.days,1,100000000)};}
function product(v,withId=false){object(v,withId?['id','productName','price']:['productName','price']);if(typeof v.productName!=='string')invalid();const productName=v.productName.trim();if(!productName||[...productName].length>60)invalid();return {...(withId?{id:v.id===undefined?randomUUID():uuid(v.id)}:{}),productName,price:integer(v.price,0,100000000)};}
function catalog(v){object(v,['periods','products','selectionMode']);const periods=list(v.periods,120).map(period),products=list(v.products,50).map(x=>product(x,true));const selectionMode=mode(v.selectionMode===undefined?'single':v.selectionMode);if(new Set(periods.map(x=>x.mm)).size!==periods.length||new Set(products.map(x=>x.id)).size!==products.length||new Set(products.map(x=>x.productName.toUpperCase().toLowerCase())).size!==products.length)fail(422,'구독기간 또는 상품이 중복되었습니다.');return {periods,products,selectionMode};}
function revision(v){return integer(v,1,Number.MAX_SAFE_INTEGER-1);}
async function body(req){if(!/^application\/json(?:\s*;|$)/i.test(req.headers.get('content-type')||''))fail(415,'application/json 형식이 필요합니다.');try{const s=await req.text();if(s.length>65536)fail(413,'요청 데이터가 너무 큽니다.');return JSON.parse(s);}catch(e){if(e instanceof ApiError)throw e;invalid();}}
async function getCatalog(){const rows=await db('GET','phyart_subscribe_catalog',{id:'eq.1',select:'revision,periods,products,selectionMode'});if(!Array.isArray(rows)||!rows.length)fail(503,'카탈로그 초기화가 필요합니다.');const {revision:rev,...data}=rows[0];try{return {...catalog(data),revision:revision(rev)};}catch{fail(503,'카탈로그 데이터 오류');}}
async function save(data,rev,uid){const validated=catalog(data);validated.periods.sort((a,b)=>a.mm-b.mm);const rows=await db('PATCH','phyart_subscribe_catalog',{id:'eq.1',revision:'eq.'+rev},{...validated,revision:rev+1,updated_by:uid});if(!Array.isArray(rows)||!rows.length)fail(409,'다른 관리자가 변경했습니다. 새로고침 후 다시 적용하세요.');return {...validated,revision:rev+1};}
async function quote(req){const q=object(await body(req),['mm','productIds','revision']);const mm=integer(q.mm,1,120),rev=revision(q.revision),ids=list(q.productIds===undefined?[]:q.productIds,50).map(uuid);const c=await getCatalog();if(rev!==c.revision)fail(409,'상품 구성이 변경되었습니다. 새로고침 후 다시 선택하세요.');const p=c.periods.find(x=>x.mm===mm);if(!p)fail(422,'구독기간이 올바르지 않습니다.');if(new Set(ids).size!==ids.length||(c.selectionMode==='single'&&ids.length>1))fail(422,'추가상품 선택 방식이 올바르지 않습니다.');const products=ids.map(id=>{const item=c.products.find(x=>x.id===id);if(!item)fail(422,'존재하지 않는 추가상품입니다.');return item;});const total=p.days+products.reduce((s,x)=>s+x.price,0);if(total>100000000)fail(422,'결제 한도 초과');return {mm:p.mm,days:p.days,products,total,revision:rev};}
const routeMethods=Object.assign(Object.create(null),{ '/config':['GET'],'/admin/me':['GET'],'/admin/enrollment':['GET'],'/catalog':['GET','POST'],'/quote':['POST'],'/subscribePeriod':['GET','POST'],'/additionalProduct':['GET','POST'],'/additionalProduct/selectionMode':['POST'],'/health':['GET']});
export default async function handler(req, route){
  const origin=req.headers.get('origin');const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Vary':'Origin'};
  if(allowedOrigins.has(origin))Object.assign(headers,{'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'GET, POST, PUT, DELETE, OPTIONS','Access-Control-Allow-Headers':'Authorization, Content-Type','Access-Control-Max-Age':'600'});
  const json=(v,status=200)=>Response.json(v,{status,headers});
  try{
    const path=route||new URL(req.url).pathname.replace(/\/$/,'')||'/',method=req.method.toUpperCase();
    const pp=/^\/subscribePeriod\/([^/]+)$/.exec(path), ap=/^\/additionalProduct\/([^/]+)$/.exec(path);
    const methods=routeMethods[path]||(pp||ap?['PUT','DELETE']:null);
    if(!methods)fail(404,'API 경로를 찾을 수 없습니다.');
    if(method==='OPTIONS'){if(origin&&!allowedOrigins.has(origin))fail(403,'허용되지 않은 Origin입니다.');return new Response(null,{status:204,headers});}
    if(!methods.includes(method))return Response.json({detail:'허용되지 않은 요청 방식입니다.'},{status:405,headers:{...headers,Allow:methods.join(', ')}});
    if(path==='/health')return json({status:'ok',version:'2026.12.09.3',runtime:'netlify-functions'});
    if(path==='/config')return json({supabaseUrl:env('SUPABASE_URL'),supabaseKey:env('SUPABASE_ANON_KEY')});
    if(path==='/admin/enrollment'){const u=await verifiedUser(req,false);return json({email:u.email??null});}
    if(path==='/admin/me'){const u=await verifiedUser(req,true);return json({id:u.id});}
    if(path==='/quote')return json(await quote(req));
    if(method==='GET'){const c=await getCatalog();return json(path==='/catalog'?c:path==='/subscribePeriod'?c.periods:{products:c.products,selectionMode:c.selectionMode});}
    const u=await verifiedUser(req,true);
    if(path==='/catalog'){const {revision:rev,...data}=object(await body(req),['revision','periods','products','selectionMode']);return json(await save(data,revision(rev),u.id));}
    const {revision:rev,...c}=await getCatalog();
    if(path==='/subscribePeriod'){const p=period(await body(req));c.periods=c.periods.filter(x=>x.mm!==p.mm).concat(p);}
    else if(path==='/additionalProduct'){c.products.push({id:randomUUID(),...product(await body(req))});}
    else if(path==='/additionalProduct/selectionMode'){c.selectionMode=mode(object(await body(req),['selectionMode']).selectionMode);}
    else if(pp){if(!/^\d+$/.test(pp[1]))invalid();const mm=integer(Number(pp[1]),1,120);if(method==='PUT'){if(!c.periods.some(x=>x.mm===mm))fail(404,'구독기간 없음');const p=period(await body(req));c.periods=c.periods.map(x=>x.mm===mm?p:x);}else c.periods=c.periods.filter(x=>x.mm!==mm);}
    else if(ap){const id=uuid(ap[1]);if(method==='PUT'){if(!c.products.some(x=>x.id===id))fail(404,'상품 없음');const p=product(await body(req));c.products=c.products.map(x=>x.id===id?{id,...p}:x);}else c.products=c.products.filter(x=>x.id!==id);}
    return json(await save(c,rev,u.id));
  }catch(e){if(e instanceof ApiError)return json({detail:e.message},e.status);console.error('PAYMANAGER unexpected error',e?.name);return json({detail:'서버 내부 오류'},500);}
}
