from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fastapi_app.main import app
spec=app.openapi()
spec["info"]["description"]="PHYART PAYMANAGER · FastAPI local / Netlify Functions production. 상품 수정은 관리자 Passkey Bearer token 필요."
(ROOT/"public/openapi.json").write_text(json.dumps(spec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
