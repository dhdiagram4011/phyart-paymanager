import {existsSync,readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const required=['public/index.html','public/docs.html','public/openapi.json','public/static/app.js','public/static/style.css','fastapi_app/main.py','requirements-fastapi.txt','netlify.toml','lib/paymanager.mjs','supabase_paymanager.sql'];
for(const p of required)assert.ok(existsSync(p),`Missing ${p}`);
const toml=readFileSync('netlify.toml','utf8');const spec=JSON.parse(readFileSync('public/openapi.json','utf8'));
for(const path of Object.keys(spec.paths)){const route=path.replace(/\{([^}]+)\}/g,':$1');assert.ok(toml.includes(`from = "${route}"`),`Missing route ${route}`);}
for(const [,name] of toml.matchAll(/to = "\/\.netlify\/functions\/([^/"]+)/g))assert.ok(existsSync(`netlify/functions/${name}.mjs`),`Missing function ${name}`);
assert.ok(toml.indexOf('from = "/subscribePeriod/phyartpaper"')<toml.indexOf('from = "/subscribePeriod/:mm"'));
assert.ok(toml.indexOf('from = "/additionalProduct/selectionMode"')<toml.indexOf('from = "/additionalProduct/:product_id"'));
console.log('PHYART PAYMANAGER build verification passed.');
