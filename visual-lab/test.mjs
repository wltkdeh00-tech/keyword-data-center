import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {validate,markup} from './core.mjs';
const s=JSON.parse(fs.readFileSync(new URL('./samples.json',import.meta.url),'utf8'));
test('all fixture specs pass',()=>s.forEach(validate));
test('reject incorrect total',()=>assert.throws(()=>validate({...s[3],items:[{label:'A',value:70},{label:'B',value:40}]})));
test('reject bad calculation',()=>assert.throws(()=>validate({...s[2],items:s[2].items.map(i=>({...i,value:i.value+1}))})));
test('reject invalid id',()=>assert.throws(()=>validate({...s[0],id:'../escape'})));
test('escape HTML',()=>assert.ok(markup({...s[1],title:'<script>'},'').includes('&lt;script&gt;')));
