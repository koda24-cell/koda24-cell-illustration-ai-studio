// Real Chromium smoke test for the isolated review, no third-party npm modules.
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import assert from 'node:assert/strict';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const chrome=spawn(process.env.CHROME||'google-chrome',['--headless','--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--remote-debugging-port=9222','--user-data-dir=/tmp/mage-review-chrome-'+process.pid,'about:blank'],{stdio:'ignore'});
const server=spawn('python3',['-m','http.server','8765','--bind','127.0.0.1','--directory','_site'],{stdio:'ignore'});
let ws;
async function poll(fn,ms=25000){const end=Date.now()+ms;while(Date.now()<end){try{const r=await fn();if(r)return r;}catch{}await sleep(200);}throw Error('timeout');}
try{
 const tabs=await poll(async()=>{const r=await fetch('http://127.0.0.1:9222/json/list');return r.ok?await r.json():null});
 ws=new WebSocket(tabs.find(x=>x.type==='page').webSocketDebuggerUrl);await once(ws,'open');
 let seq=0;const pending=new Map();
 ws.addEventListener('message',event=>{const m=JSON.parse(event.data);if(m.id&&pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result);}});
 function send(method,params={}){return new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));setTimeout(()=>{if(pending.delete(id))reject(Error('CDP timeout '+method));},15000).unref();});}
 async function ev(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
 await send('Page.enable');await send('Runtime.enable');await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await send('Page.navigate',{url:'http://127.0.0.1:8765/mage-review.html'});
 await poll(()=>ev("document.readyState==='complete' && typeof load==='function'"));
 assert.equal(await ev("document.documentElement.scrollWidth <= innerWidth+1"),true);
 for(const element of ['fire','freeze','thunder']){
  await ev("document.getElementById('element').value="+JSON.stringify(element)+"; document.getElementById('element').onchange(); document.getElementById('load').click();");
  await poll(()=>ev("document.getElementById('status').textContent==='再生準備完了'"),90000);
  assert.deepEqual(await ev("[actor.width,actor.height,effect.width,effect.height]"),[5400,4458,2048,1536]);
  await ev("document.getElementById('frame').value=28; document.getElementById('frame').oninput(); document.getElementById('only').checked=true; draw();");
  assert.equal(await ev("frame"),28);
  assert.ok(await ev("ctx.getImageData(0,0,338,372).data.some((v,i)=>i%4===3&&v>0)"));
  await ev("document.getElementById('only').checked=false; document.getElementById('stop').click(); document.getElementById('step').click();");
  assert.equal(await ev("frame"),1);
  await ev("document.getElementById('speed').value='2'; document.getElementById('play').click();");
  await poll(()=>ev("document.getElementById('status').textContent==='待機姿勢へ復帰'"));
  assert.equal(await ev("frame===0 && !playing"),true);
 }
 await ev("document.getElementById('candidate').value='expressive'; document.getElementById('candidate').onchange(); document.getElementById('load').click();");
 await poll(()=>ev("document.getElementById('status').textContent==='再生準備完了'"),90000);
 await ev("document.getElementById('play').click(); window.dispatchEvent(new Event('pagehide'));");
 assert.equal(await ev("!playing && actor===null && effect===null"),true);
 console.log('Chromium mobile viewport: all 3 effects, two candidates, seek, playback completion, cancellation PASS');
}finally{if(ws)ws.close();chrome.kill();server.kill();}
