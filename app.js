const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let LABEL={};const labelOf=n=>LABEL[n]||String(n).replace(/^x:/,'');
const YES=['yes','yeah','yep','confirm','ok','okay','sure','place order','అవును','సరే','నిర్ధారించు','కన్ఫర్మ్','ఓకే','हाँ','हां','जी हाँ','ठीक है','कन्फर्म','पुष्टि','जी'];
const NO=['no','nope','cancel','stop','నో','వద్దు','రద్దు','नहीं','नही','रद्द','कैंसल','मत'];
let menu=[],cart=[],lang='en-IN',cat='All',rec=null,listening=false,lastText='',msgs={},micErr=false,awaiting=false,lastReply='',instr='',cstate={stage:'idle',last:null,pending:[],instr:''};
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
const item=id=>menu.find(m=>m.id===id), key=l=>l.id+'|'+l.notes.join(',');
async function api(url,opts){const r=await fetch(url,opts);const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||'Request failed');return d}
function toast(t){const e=$('toast');e.textContent=t;e.style.display='block';setTimeout(()=>e.style.display='none',3000)}
function showErr(t){$('err').textContent=t;$('err').style.display=t?'block':'none';$('retry').style.display=t?'inline-block':'none'}
function addMsg(role,text){const d=document.createElement('div');d.className='msg '+role;
 d.innerHTML=`<span>${esc(text)}</span>`+(role==='bot'?'<button class="mini" title="Replay" onclick="speak(this.previousSibling.textContent)">🔊</button>':'');
 $('chat').appendChild(d);$('chat').scrollTop=$('chat').scrollHeight;return d}
function showReply(t){if(t)addMsg('bot',t)}
function setChips(l){$('qr').innerHTML=(l||[]).map(c=>`<button class="chip" onclick="submitText(this.textContent)">${esc(c)}</button>`).join('')}
function resetChat(){cstate={stage:'idle',last:null,pending:[],instr:''}}
function intent(t){t=' '+t.toLowerCase().replace(/[.,!?।]/g,' ').replace(/\s+/g,' ')+' ';if(t.trim().split(' ').length>5)return null;
 const has=a=>a.some(w=>/^[a-z ]+$/.test(w)?t.includes(' '+w+' '):t.includes(w));return has(NO)?'no':has(YES)?'yes':null}
// ---- languages ----
async function initLangs(){const ls=await api('/api/languages');
 const mk=l=>`<button class="chip" data-c="${l.code}" data-p="${l.parser}">${l.native} <small>${l.name}</small></button>`;
 $('langs').innerHTML=ls.filter(l=>l.tier==1).map(mk).join('')+'<button class="chip more" id="more">＋ More languages</button>';
 $('more-langs').innerHTML=ls.filter(l=>l.tier==2).map(mk).join('');
 $('more').onclick=()=>{$('more-langs').classList.toggle('open');$('more').textContent=$('more-langs').classList.contains('open')?'− Fewer languages':'＋ More languages'};
 document.querySelectorAll('.chip[data-c]').forEach(b=>b.onclick=()=>setLang(b.dataset.c,b.dataset.p==='true'));setLang('en-IN',true)}
async function setLang(code,full){if(listening)stopMic();awaiting=false;resetChat();lang=code;
 document.querySelectorAll('.chip[data-c]').forEach(b=>b.classList.toggle('on',b.dataset.c===code));
 let h=`Speech recognition language: <b>${code}</b>.`;
 if(!SR)h+=' ⚠️ This browser has no speech recognition — use Chrome/Edge, or type below.';
 if(!full)h+=' Item dictionary for this language is not built yet: digits and English item names work; replies are in English.';
 $('lang-hint').innerHTML=h;msgs=await api('/api/messages/'+code).catch(()=>({}));showErr('');submitText('__greet__',true)}
// ---- speech output (waits for voices, resolves true when finished speaking) ----
async function speak(text){if(!text)return false;const code=['en','te','hi'].includes(lang.split('-')[0])?lang:'en-IN';
 const r=await VD.speak(text,code);
 if(!r&&code!=='en-IN')toast('No '+code+' voice on this device — reply shown as text. Install a voice in your OS settings or tick “Use online voice”.');return !!r}
// ---- speech input ----
function startMic(){showErr('');if(!SR){showErr('Speech recognition is not supported in this browser. Please use Chrome or Edge, or type your order below.');return}
 if(listening)return;rec=new SR();rec.lang=lang;rec.interimResults=true;rec.continuous=false;micErr=false;
 rec.onstart=()=>{listening=true;$('mic').classList.add('live');$('mic').textContent='⏹️';$('mic-state').textContent=awaiting?'Listening for yes / no…':'Listening… tap to stop'};
 rec.onresult=e=>{let t='';for(const r of e.results)t+=r[0].transcript;$('heard').textContent=t;lastText=t};
 rec.onerror=e=>{micErr=true;const m={'not-allowed':'Microphone permission denied. Allow mic access and retry.','service-not-allowed':'Microphone permission denied.','no-speech':'I did not hear anything. Please try again.','language-not-supported':'This browser does not support speech recognition for '+lang+'. Try another language or type your order.','audio-capture':'No microphone found.','network':'Speech service unreachable (Chrome needs internet for recognition).'};showErr(m[e.error]||'Speech error: '+e.error)};
 rec.onend=()=>{listening=false;$('mic').classList.remove('live');$('mic').textContent='🎙️';$('mic-state').textContent='Tap the mic and speak your order';if(lastText&&!micErr)submitText(lastText)};
 lastText='';$('heard').textContent='…';try{rec.start()}catch(e){showErr('Could not start microphone: '+e.message)}}
function stopMic(){try{rec&&rec.stop()}catch(e){}}
async function submitText(text,noMic){showErr('');$('heard').textContent='';
 if(text!=='__greet__')addMsg('user',text);
 const t=document.createElement('div');t.className='msg bot typing';t.innerHTML='<i></i><i></i><i></i>';$('chat').appendChild(t);$('chat').scrollTop=$('chat').scrollHeight;
 try{cstate.instr=instr;
  const d=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,lang,cart,state:cstate})});
  t.remove();cart=d.cart;cstate=d.state;instr=cstate.instr||'';render();addMsg('bot',d.reply);setChips(d.chips);
  const spoke=await speak(d.reply);
  if(d.action==='place_order'){await placeOrder();return}
  if(!noMic&&d.action!=='clear'&&$('hf').checked&&!listening)startMic()
 }catch(e){t.remove();showErr(e.message)}}
// ---- menu & cart ----
function addLine(l){const k=key(l),ex=cart.find(c=>key(c)===k);if(ex)ex.qty+=l.qty;else cart.push({id:l.id,qty:l.qty,notes:[...l.notes]})}
function change(k,d){resetChat();const c=cart.find(c=>key(c)===k);if(!c)return;c.qty+=d;if(c.qty<=0)cart=cart.filter(x=>x!==c);render()}
function toggleNote(k,n){resetChat();const c=cart.find(c=>key(c)===k);if(!c)return;
 if(c.notes.includes(n))c.notes=c.notes.filter(x=>x!==n);else{c.notes=c.notes.filter(x=>!(n==='spicy'&&x==='less_spicy')&&!(n==='less_spicy'&&x==='spicy'));c.notes.push(n)}
 c.notes.sort();const o=cart.find(x=>x!==c&&key(x)===key(c));if(o){o.qty+=c.qty;cart=cart.filter(x=>x!==c)}render()}
function drawMenu(){const cats=['All',...new Set(menu.map(m=>m.cat))];
 $('filters').innerHTML=cats.map(c=>`<button class="chip ${c===cat?'on':''}" onclick="cat='${c}';drawMenu()">${c}</button>`).join('');
 $('menu').innerHTML=menu.filter(m=>cat==='All'||m.cat===cat).map(m=>{const q=cart.find(c=>c.id===m.id&&!c.notes.length);
 return `<div class="dish" data-dish="${m.id}"><div class="pic">${photo(m)}</div><div class="b"><h3>${esc(m.name)}</h3><p>${esc(m.desc)} <button class="mini" onclick="describe(${m.id})">🔊 About this dish</button></p>
 <div class="row"><span class="price">₹${m.price}</span>${q?`<div class="qty"><button onclick="change('${m.id}|',-1)">−</button><b>${q.qty}</b><button onclick="change('${m.id}|',1)">+</button></div>`:`<button class="btn" onclick="addLine({id:${m.id},qty:1,notes:[]});render()">Add</button>`}</div></div></div>`}).join('')}
function photo(m){return `<img src="${esc(m.imgs[0])}" alt="${esc(m.name)}" loading="lazy" data-i="0" data-e="${m.emoji}" data-l="${esc(JSON.stringify(m.imgs))}" onerror="imgNext(this)">`}
function imgNext(img){const l=JSON.parse(img.dataset.l),i=+img.dataset.i+1;if(i<l.length){img.dataset.i=i;img.src=l[i]}else{const s=document.createElement('span');s.textContent=img.dataset.e;s.style.fontSize='3.6rem';img.replaceWith(s)}}
const total=()=>cart.reduce((s,c)=>s+item(c.id).price*c.qty,0);
function render(){drawMenu();
 $('cart').innerHTML=cart.length?cart.map(c=>{const m=item(c.id),k=key(c);return `<div class="line"><div class="row"><b>${esc(m.name)}</b><span>₹${m.price*c.qty}</span></div>
  <div>${m.opts.map(n=>`<button class="mini ${c.notes.includes(n)?'on':''}" onclick="toggleNote('${k}','${n}')">${labelOf(n)}</button>`).join('')}</div>
  <div class="row" style="margin-top:8px"><div class="qty"><button onclick="change('${k}',-1)">−</button><b>${c.qty}</b><button onclick="change('${k}',1)">+</button></div><span class="hint">₹${m.price} each</span></div></div>`}).join('')+
  `<textarea class="instr" id="instr" rows="2" maxlength="300" placeholder="Special instructions for the kitchen (e.g. allergies, pack separately)" oninput="instr=this.value">${esc(instr)}</textarea>
  <div class="total"><span>Total</span><span>₹${total()}</span></div><button class="btn" style="width:100%" onclick="openSummary()">Review &amp; Confirm</button><button class="btn ghost" style="width:100%;margin-top:8px" onclick="cart=[];instr='';resetChat();render();addMsg('bot',msgs.cleared||'Cart cleared.')">Clear cart</button>`
  :'<div class="empty">🍽️<br>Your cart is empty.<br>Speak or tap “Add” to begin.</div>'}
function openSummary(){awaiting=false;$('summary').innerHTML=cart.map(c=>{const m=item(c.id);return `<div class="line"><div class="row"><span><b>${c.qty}×</b> ${esc(m.name)}</span><span>₹${m.price*c.qty}</span></div><small>₹${m.price} each${c.notes.length?' · '+c.notes.map(n=>labelOf(n)).join(', '):''}</small></div>`}).join('')+(instr.trim()?`<div class="say">📝 ${esc(instr.trim())}</div>`:'')+`<div class="total"><span>Total</span><span>₹${total()}</span></div>`;$('modal').classList.add('open')}
$('cancel-order').onclick=()=>{$('modal').classList.remove('open');toast(msgs.cancel||'Order cancelled')};
async function placeOrder(){if(!cart.length)return;const b=$('confirm-order');b.disabled=true;b.innerHTML='<span class="spin"></span>Placing…';
 try{const o=await api('/api/orders',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({items:cart,lang,instructions:instr})});
  cart=[];instr='';awaiting=false;resetChat();setChips(null);render();$('modal').classList.remove('open');const t=msgs.placed||'Order placed!';toast('✅ Order #'+o.id+' sent to kitchen');$('heard').textContent='';addMsg('bot',t+' (Order #'+o.id+', ₹'+o.total+' — sent to the kitchen)');speak(t)}
 catch(e){alert('Could not place order: '+e.message)}finally{b.disabled=false;b.textContent='Confirm Order'}}
$('confirm-order').onclick=placeOrder;
$('mic').onclick=()=>listening?stopMic():startMic();
$('retry').onclick=()=>{showErr('');startMic()};
$('typed').onsubmit=e=>{e.preventDefault();const v=$('typed-in').value.trim();if(v)submitText(v),$('typed-in').value=''};
(async()=>{try{menu=await api('/api/menu');LABEL=await api('/api/labels').catch(()=>({}));await initLangs();render()}catch(e){$('menu').innerHTML='<div class="empty">Could not load menu: '+esc(e.message)+'</div>'}})();

function hilite(id){const el=document.querySelector(`[data-dish="${id}"]`);if(el){el.scrollIntoView({behavior:'smooth',block:'center'});el.style.outline='3px solid var(--orange)';setTimeout(()=>el.style.outline='',2500)}}
async function describe(id){try{const d=await api('/api/describe/'+id+'?lang='+lang);showReply(d.message);hilite(id);speak(d.message)}catch(e){showErr(e.message)}}

$('vo').checked=VD.online();$('vo').onchange=e=>VD.setOnline(e.target.checked);
