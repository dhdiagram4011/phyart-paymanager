# PHYART PAYMANAGER — FastAPI / Netlify dual edition v2026.12.09.3

## 개요
첨부 PLAKE API ZIP의 구조를 분석하여 Python FastAPI 로컬 실행부와 Netlify Functions 운영 실행부를 함께 제공합니다. 기존 PAYMANAGER v2026.12.09.2의 관리자 HTML/CSS/JS, 로고, Supabase SQL과 API 계약을 유지합니다. Python FastAPI 자체를 Netlify에서 실행하는 것은 아니며, 운영에서는 Node.js 22 Functions가 동일 REST API를 제공합니다. `netlify.toml`의 명시적 200 rewrite, `public/docs.html`, `public/openapi.json`은 PLAKE 방식과 동일합니다. 별도 구독 사이트는 기존 PHYART_SUBSCRIBE_NETLIFY_v2026.12.09.1 사용. 기존 운영 DB와 환경변수는 보존합니다.

## 1. DB 준비 (이미 완료했으면 건너뛰기)
- DB 백업 후 Supabase SQL Editor에서 `supabase_paymanager.sql` 실행. 기존 SQL과 동일하고 초기 카탈로그 INSERT는 ON CONFLICT DO NOTHING이므로 기존 가격을 덮어쓰지 않습니다.
- Authentication > Users에서 관리자 계정을 초대하고 실제 UUID 확인. SQL Editor에서 아래 구문 실행.
```sql
insert into public.phyart_paymanager_admins(user_id)
values ('실제 관리자 UUID')
on conflict(user_id) do update set enabled=true;
```
- 예시 UUID를 그대로 실행하지 않습니다. 기존 관리자 목록이 있으면 다시 등록할 필요 없습니다.

## 2. Netlify 프로젝트 만들기
압축을 해제하고 루트에 `netlify.toml`이 있는지 확인합니다. 신규 Netlify 프로젝트를 만들어 기존 subscribe 프로젝트와 분리합니다. GitHub 비공개 저장소에 압축을 해제한 전체 소스를 올리고 Netlify의 Add new project / Import an existing project로 연결하거나, 아래 CLI 방식을 사용합니다. `.env` 및 실제 키는 절대 Git에 올리지 마세요.

빌드 설정 (netlify.toml 자동 인식):
- Base directory: 루트(빈값)
- Build command: `npm run build`
- Publish directory: `public`
- Functions directory: `netlify/functions`
- Node: 22

## 3. 환경변수
Netlify 프로젝트 설정 > Environment variables에서 아래 변수를 등록합니다. Functions 및 Production 컨텍스트에서 사용 가능하도록 설정합니다. Free 플랜에서는 scope 지정이 제공되지 않을 수 있으므로 기본 범위로 등록합니다. 설정 후 새로 배포합니다.

| 이름 | 값 |
| --- | --- |
| SUPABASE_URL | https://실제프로젝트.supabase.co |
| SUPABASE_ANON_KEY | 기존 프로젝트의 anon JWT 키 |
| SUPABASE_SERVICE_ROLE_KEY | 기존 프로젝트의 service_role JWT 키 (비밀값) |

이 패키지는 기존 legacy JWT anon/service_role 키 형식을 사용합니다. sb_secret_ 키를 그대로 service_role JWT로 넣는 방식은 이 버전에서 검증하지 않았습니다. service_role은 Netlify 서버에서만 사용하며 `/config`는 공개 anon 키만 반환합니다. 관리자 프로젝트에 LIGHTPAY 또는 SOLAPI 키는 필요 없습니다. 구독 사이트의 기존 결제 관련 환경변수는 그대로 유지합니다.

## 4. CLI 배포 (Git 없이 가능)
Node.js 22 LTS 설치 후 압축 해제한 루트에서 PowerShell 또는 터미널 실행.
```bash
npm run build
npx netlify-cli login
npx netlify-cli init
npx netlify-cli deploy --build
npx netlify-cli deploy --build --prod
```
`init`에서 프로젝트 생성/연결을 진행합니다. 기존에 생성된 프로젝트에 연결하려면 `npx netlify-cli link`를 대신 사용합니다. Netlify UI에서 환경변수를 먼저 등록하고, `deploy --build`로 생성한 테스트 URL에서 health, catalog, swagger를 확인한 다음 production 배포를 수행하세요. CLI 프롬프트는 버전에 따라 다를 수 있습니다. **Netlify Drop의 public 폴더 단독 업로드는 Functions가 빠지므로 사용하지 마세요.** CLI 실행에는 인터넷 및 Netlify 계정이 필요합니다.

## 5. 도메인
Netlify Domain management > Add a domain에서 paymanager.phyart.info 등록. 외부 DNS를 사용한다면 CNAME paymanager를 Netlify 화면에 표시되는 실제 프로젝트의 *.netlify.app 호스트로 지정합니다. 기존 paymanager DNS가 Cloudflare Tunnel에 연결되었으면 테스트 후 전환하세요. Cloudflare DNS에서 우선 DNS only(회색 구름) 설정으로 Netlify 인증서 발급을 확인하세요. Netlify HTTPS 인증서 활성화 확인. 별도 유료 SSL은 필요하지 않습니다.

## 6. Supabase Passkey
공식 문서: https://supabase.com/docs/guides/auth/passkeys
- Authentication > Passkeys: Enable Passkey authentication. 프로젝트에 기능이 제공되어야 합니다.
- RP display name: PHYART SUBSCRIBE MANAGER
- RP ID: paymanager.phyart.info (신규 설정인 경우). 이미 다른 서비스에 Passkey가 등록되어 있다면 기존 RP ID를 변경하면 기존 Passkey가 무효화될 수 있으므로 기존 설정 확인 후 호환되는 RP ID/origin 또는 별도 프로젝트 설계를 검토하세요.
- RP Origins: https://paymanager.phyart.info
- Authentication > URL Configuration > Redirect URLs: https://paymanager.phyart.info/ 추가. 기존 Site URL은 임의 변경 금지.
- 관리자 초대 또는 일회성 매직링크의 redirect_to가 위 주소를 향하도록 설정합니다. 관리자 UUID가 허용 목록에 등록되어 있어야 합니다. 첫 등록 세션으로 접속하여 최초 Passkey 등록을 클릭한 뒤 로그아웃하고 Passkey로 재로그인합니다.
- 서버는 Supabase Auth /user에서 세션을 검증하고 관리자 허용 목록 및 JWT AMR method=passkey를 검사합니다. 이메일/OTP 세션은 최초 등록만 가능하고 상품 수정 불가. 실기기에서 AMR 규격이 일치하는지 확인 필수. 불일치 시 검증을 제거하지 마세요.
- 기존 프론트엔드는 Supabase JS CDN 모듈을 사용합니다. HTTPS 및 CDN 연결 필요. Swagger UI도 버전 고정 CDN을 사용합니다. 실제 CDN 로딩과 기기별 로그인은 배포 후 확인 필요.

## 7. API 확인
```bash
curl -i https://paymanager.phyart.info/health
curl -i https://paymanager.phyart.info/catalog
curl -i https://paymanager.phyart.info/subscribePeriod
curl -i https://paymanager.phyart.info/additionalProduct
```
Swagger: https://paymanager.phyart.info/subscribePeriod/phyartpaper
OpenAPI: https://paymanager.phyart.info/openapi.json (기존 /subscribePeriod/openapi.json 주소도 유지)
공개 API는 GET catalog, subscribePeriod, additionalProduct 및 POST quote. /config는 공개 anon 키만 반환. 모든 상품 쓰기 API는 관리자 Passkey Bearer token 필요. 요청 형식/경로는 이전과 동일. `mm` 개월, `days` 가격(원). 추가상품 `productName`, `price`. `POST /catalog`는 전체 일괄 적용. `/quote`는 서버에서 재계산하며 버전 불일치 시 409. CORS는 기존 두 운영 도메인만 허용합니다.

구독 사이트 환경변수 PAYMANAGER_API_URL=https://paymanager.phyart.info 그대로 유지. v2026.12.09.1 구독 사이트가 이미 적용되었다면 이번 변경만으로 별도 재배포 필요 없음. 이전 구독 사이트라면 이전에 제공된 SUBSCRIBE_NETLIFY ZIP을 배포하고 검증 필요. 고객의 결제 테스트 및 콜백 검증은 별도 수행해야 합니다.

## 8. 테스트/제약
`npm run build`: 파일 및 라우팅 검사와 Netlify 모의 테스트 7개 통과. `python -m unittest discover -s tests -v`: FastAPI 모의 테스트 5개 통과. 고정 및 동적 rewrite 요청을 원래 URL과 함수 내부 URL로 모의 검증했습니다. 실제 Netlify의 rewrite 처리는 배포 후 추가 확인해야 합니다. 실제 Netlify 배포, 실 Supabase, WebAuthn 기기 인증, 외부 CDN 렌더링, LightPay 결제는 실행하지 못했습니다. `/health`는 함수 실행 확인용이며 DB 연결은 `/catalog`로 확인해야 합니다. Netlify 플랜별 사용량/함수 제한이 적용됩니다. PLAKE 원본 CSS 미확보로 이전 버전의 유사 디자인을 그대로 유지했습니다. Swagger는 `public/openapi.json`을 사용합니다. 로컬 FastAPI에서는 자동 생성되며, API 변경 후 `python scripts/export_openapi.py`를 실행하여 Netlify의 정적 스펙을 갱신합니다.

## 9. Python FastAPI 로컬 실행 (PLAKE와 동일)
Python 3.10 이상 권장. 프로젝트 루트에서 실행합니다.
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-fastapi.txt
```
`.env.example`을 `.env`로 복사한 후 실제 Supabase 값 입력. 운영 카탈로그를 직접 변경할 수 있으므로 로컬 쓰기 테스트에는 별도 테스트 프로젝트 사용 권장.
```bash
python run_fastapi_local.py
```
로컬 로그인: http://127.0.0.1:8000/ (실제 Passkey는 등록 RP ID/origin에 종속되므로 로컬 주소에서 동작하지 않을 수 있음)
로컬 Swagger: http://127.0.0.1:8000/subscribePeriod/phyartpaper
로컬 OpenAPI: http://127.0.0.1:8000/openapi.json
```bash
python -m unittest discover -s tests -v
python scripts/export_openapi.py
```

## 10. 배포 파일 구조
- fastapi_app/main.py: Python FastAPI
- run_fastapi_local.py, requirements-fastapi.txt: 로컬 실행
- netlify/functions/*.mjs: 11개 API 함수 (실제 Netlify 런타임)
- lib/paymanager.mjs: 공통 인증, DB, 입력 검증 및 API 로직
- public/index.html, public/static/: 관리자 화면
- public/docs.html, public/openapi.json: Swagger UI 및 정적 API 스펙
- netlify.toml: PLAKE와 동일한 rewrite 기반 URL 매핑
- scripts/verify-build.js: 빌드 검사
- tests/, node-tests/: 두 런타임의 모의 테스트

PLAKE의 apikey 인증은 복사하지 않았습니다. PAYMANAGER 기존 Passkey + 관리자 UUID 검증을 유지하여 고객의 조회/quote는 공개하고, 상품 편집은 관리자 세션만 허용합니다. 기존 PLAKE 서비스나 데이터는 수정하지 않았습니다.
