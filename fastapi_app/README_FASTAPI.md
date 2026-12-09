# Local FastAPI

PLAKE API와 동일하게 로컬 FastAPI, 운영 Netlify Functions를 분리합니다.
프로젝트 루트에서 `pip install -r requirements-fastapi.txt` 후 `.env.example`을 참고해 `.env`를 설정하고 `python run_fastapi_local.py` 실행.

Swagger: http://127.0.0.1:8000/subscribePeriod/phyartpaper

API 스펙 변경 후 `python scripts/export_openapi.py` 실행. Netlify 런타임도 함께 수정 후 `npm run build`로 검사합니다.
실제 인증 및 결제 테스트는 별도로 필요합니다.
