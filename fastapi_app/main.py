import os, json, base64
from pathlib import Path
from uuid import UUID, uuid4
from typing import Literal, Annotated
import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Header, Request, Path as ApiPath
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, model_validator
load_dotenv()
ROOT=Path(__file__).resolve().parents[1]/'public'
app=FastAPI(title='PHYART SUBSCRIBE MANAGER',version='2026.12.09.3',docs_url='/subscribePeriod/phyartpaper',redoc_url=None,openapi_url='/subscribePeriod/openapi.json')
app.add_middleware(CORSMiddleware,allow_origins=['https://subscribe.phyart.info','https://paymanager.phyart.info'],allow_methods=['GET','POST','PUT','DELETE'],allow_headers=['Authorization','Content-Type'],allow_credentials=False)
@app.middleware('http')
async def headers(request: Request, call_next):
    r=await call_next(request); r.headers['Cache-Control']='no-store'; r.headers['X-Content-Type-Options']='nosniff'; r.headers['X-Frame-Options']='DENY'; r.headers['Referrer-Policy']='no-referrer'; return r

def env(key):
    v=os.getenv(key)
    if not v: raise HTTPException(503,'서버 환경변수 설정이 필요합니다.')
    return v

def db(method,path,params=None,body=None):
    key=env('SUPABASE_SERVICE_ROLE_KEY')
    try:
        r=httpx.request(method,env('SUPABASE_URL').rstrip('/')+'/rest/v1/'+path,params=params,json=body,headers={'apikey':key,'Authorization':'Bearer '+key,'Prefer':'return=representation'},timeout=10)
        r.raise_for_status(); return r.json() if r.content else None
    except (httpx.HTTPError,ValueError): raise HTTPException(503,'상품 데이터베이스 연결 오류')

bearer=HTTPBearer(auto_error=False)
def verified_user(creds: HTTPAuthorizationCredentials|None):
    if not creds: raise HTTPException(401,'인증이 필요합니다.')
    token=creds.credentials
    try:
        r=httpx.get(env('SUPABASE_URL').rstrip('/')+'/auth/v1/user',headers={'apikey':env('SUPABASE_ANON_KEY'),'Authorization':'Bearer '+token},timeout=10)
    except httpx.HTTPError: raise HTTPException(503,'인증 서버 연결 오류')
    if r.status_code==429 or r.status_code>=500: raise HTTPException(503,'인증 서버 연결 오류')
    if r.status_code!=200: raise HTTPException(401,'유효하지 않은 세션입니다.')
    try:
        user=r.json(); uid=str(UUID(user['id'])); b=token.split('.')[1]; claims=json.loads(base64.urlsafe_b64decode(b+'='*(-len(b)%4)))
        if claims.get('sub')!=uid: raise ValueError()
    except (ValueError,KeyError,IndexError,TypeError): raise HTTPException(401,'인증 정보 오류')
    rows=db('GET','phyart_paymanager_admins',{'user_id':'eq.'+uid,'enabled':'eq.true','select':'user_id'})
    if not rows: raise HTTPException(403,'관리자 권한이 없습니다.')
    return user,claims

def admin(creds: HTTPAuthorizationCredentials|None=Depends(bearer)):
    user,claims=verified_user(creds)
    # Supabase /auth/v1/user validates token signature and expiry before reading AMR.
    if not isinstance(claims.get('amr'),list) or not any(isinstance(x,dict) and x.get('method')=='passkey' for x in (claims.get('amr') or [])):
        raise HTTPException(403,'Passkey로 다시 로그인해 주세요.')
    return user['id']

class Model(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
class Period(Model):
    mm: Annotated[int,Field(strict=True,ge=1,le=120)]
    days: Annotated[int,Field(strict=True,ge=1,le=100000000)] # KRW, requested parameter name
class ProductInput(Model):
    productName: Annotated[str,Field(min_length=1,max_length=60)]
    price: Annotated[int,Field(strict=True,ge=0,le=100000000)]
class Product(ProductInput):
    id: UUID=Field(default_factory=uuid4)
class Catalog(Model):
    periods: list[Period]=Field(max_length=120)
    products: list[Product]=Field(max_length=50)
    selectionMode: Literal['single','multiple']='single'
    @model_validator(mode='after')
    def unique(self):
        if len({p.mm for p in self.periods})!=len(self.periods): raise ValueError('구독기간 중복')
        if len({p.id for p in self.products})!=len(self.products): raise ValueError('상품 ID 중복')
        if len({p.productName.casefold() for p in self.products})!=len(self.products): raise ValueError('상품명 중복')
        return self
class Publish(Catalog):
    revision: Annotated[int,Field(strict=True,ge=1)]
class Quote(Model):
    mm: Annotated[int,Field(strict=True,ge=1,le=120)]
    productIds: list[UUID]=Field(default_factory=list,max_length=50)
    revision: Annotated[int,Field(strict=True,ge=1)]

def get_catalog():
    rows=db('GET','phyart_subscribe_catalog',{'id':'eq.1','select':'revision,periods,products,selectionMode'})
    if not rows: raise HTTPException(503,'카탈로그 초기화가 필요합니다.')
    try:
        d=rows[0]; validated=Publish.model_validate(d); return validated.model_dump(mode='json')
    except (ValueError,TypeError,KeyError): raise HTTPException(503,'카탈로그 데이터 오류')

def save_catalog(payload: Catalog,rev: int,uid: str):
    data=payload.model_dump(mode='json'); data['periods'].sort(key=lambda x:x['mm'])
    rows=db('PATCH','phyart_subscribe_catalog',{'id':'eq.1','revision':'eq.'+str(rev)},dict(data,revision=rev+1,updated_by=uid))
    if not rows: raise HTTPException(409,'다른 관리자가 변경했습니다. 새로고침 후 다시 적용하세요.')
    return dict(data,revision=rev+1)

def current_model():
    d=get_catalog(); return Catalog.model_validate({k:v for k,v in d.items() if k!='revision'}),d['revision']

def commit(c,rev,uid):
    try: c=Catalog.model_validate(c.model_dump(mode='json'))
    except ValueError: raise HTTPException(422,'구독기간 또는 상품이 중복되거나 허용 범위를 벗어났습니다.')
    return save_catalog(c,rev,uid)

@app.get('/',include_in_schema=False)
def index(): return FileResponse(ROOT/'index.html')
@app.get('/health')
def health(): return {'status':'ok','version':'2026.12.09.3','runtime':'fastapi'}
@app.get('/openapi.json',include_in_schema=False)
def openapi_alias(): return app.openapi()
@app.get('/config')
def config(): return {'supabaseUrl':env('SUPABASE_URL'),'supabaseKey':env('SUPABASE_ANON_KEY')}
@app.get('/admin/enrollment')
def enrollment(creds: HTTPAuthorizationCredentials|None=Depends(bearer)):
    user,_=verified_user(creds); return {'email':user.get('email')}
@app.get('/admin/me')
def me(uid=Depends(admin)): return {'id':uid}
@app.get('/catalog')
def catalog(): return get_catalog()
@app.post('/catalog')
def publish(payload:Publish,uid=Depends(admin)):
    return save_catalog(Catalog.model_validate(payload.model_dump(exclude={'revision'})),payload.revision,uid)
@app.get('/subscribePeriod')
def periods(): return get_catalog()['periods']
@app.post('/subscribePeriod')
def add_period(p:Period,uid=Depends(admin)):
    c,rev=current_model(); c.periods=[x for x in c.periods if x.mm!=p.mm]+[p]; return commit(c,rev,uid)
@app.put('/subscribePeriod/{mm}')
def edit_period(mm:Annotated[int,ApiPath(ge=1,le=120)],p:Period,uid=Depends(admin)):
    c,rev=current_model()
    if not any(x.mm==mm for x in c.periods): raise HTTPException(404,'구독기간 없음')
    c.periods=[p if x.mm==mm else x for x in c.periods]; return commit(c,rev,uid)
@app.delete('/subscribePeriod/{mm}')
def del_period(mm:Annotated[int,ApiPath(ge=1,le=120)],uid=Depends(admin)):
    c,rev=current_model(); c.periods=[x for x in c.periods if x.mm!=mm]; return commit(c,rev,uid)
@app.get('/additionalProduct')
def products():
    c=get_catalog(); return {'products':c['products'],'selectionMode':c['selectionMode']}
@app.post('/additionalProduct')
def add_product(p:ProductInput,uid=Depends(admin)):
    c,rev=current_model(); c.products.append(Product(**p.model_dump())); return commit(c,rev,uid)
@app.put('/additionalProduct/{product_id}')
def edit_product(product_id:UUID,p:ProductInput,uid=Depends(admin)):
    c,rev=current_model()
    if not any(x.id==product_id for x in c.products): raise HTTPException(404,'상품 없음')
    c.products=[Product(id=product_id,**p.model_dump()) if x.id==product_id else x for x in c.products]; return commit(c,rev,uid)
@app.delete('/additionalProduct/{product_id}')
def del_product(product_id:UUID,uid=Depends(admin)):
    c,rev=current_model(); c.products=[x for x in c.products if x.id!=product_id]; return commit(c,rev,uid)
class Mode(Model): selectionMode: Literal['single','multiple']
@app.post('/additionalProduct/selectionMode')
def mode(p:Mode,uid=Depends(admin)):
    c,rev=current_model(); c.selectionMode=p.selectionMode; return commit(c,rev,uid)
@app.post('/quote')
def quote(q:Quote):
    c,rev=current_model()
    if rev!=q.revision: raise HTTPException(409,'상품 구성이 변경되었습니다. 새로고침 후 다시 선택하세요.')
    p=next((p for p in c.periods if p.mm==q.mm),None)
    if not p: raise HTTPException(422,'구독기간이 올바르지 않습니다.')
    if len(set(q.productIds))!=len(q.productIds) or (c.selectionMode=='single' and len(q.productIds)>1): raise HTTPException(422,'추가상품 선택 방식이 올바르지 않습니다.')
    lookup={p.id:p for p in c.products}
    if any(i not in lookup for i in q.productIds): raise HTTPException(422,'존재하지 않는 추가상품입니다.')
    selected=[lookup[i] for i in q.productIds]; total=p.days+sum(x.price for x in selected)
    if total>100000000: raise HTTPException(422,'결제 한도 초과')
    return {'mm':p.mm,'days':p.days,'products':[x.model_dump(mode='json') for x in selected],'total':total,'revision':rev}
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
