/* Shared speech output. Order: installed device voice -> (optional) online voice -> English default.
   Online fallback uses Google Translate's unofficial text-to-speech URL: free, no API key, needs internet, may change. */
(function () {
  const S = window.speechSynthesis; let stopped = false, audio = null;
  const online = () => localStorage.getItem('vdOnline') !== '0';
  function voices() { return new Promise(r => { if (!S) return r([]); const v = S.getVoices(); if (v.length) return r(v);
    const t = setTimeout(() => r(S.getVoices()), 1500); S.onvoiceschanged = () => { clearTimeout(t); r(S.getVoices()); }; }); }
  const norm = l => l.replace('_', '-').toLowerCase();
  const pick = (vs, c) => { c = c.toLowerCase(); const p = c.split('-')[0]; return vs.find(v => norm(v.lang) === c) || vs.find(v => norm(v.lang).split('-')[0] === p); };
  function chunks(t, max) { const out = []; let cur = '';
    for (const s of t.split(/(?<=[.!?।])\s+/)) { if ((cur + ' ' + s).trim().length <= max) cur = (cur + ' ' + s).trim();
      else { if (cur) out.push(cur); cur = s; while (cur.length > max) { let i = cur.lastIndexOf(' ', max); if (i < 1) i = max; out.push(cur.slice(0, i)); cur = cur.slice(i).trim(); } } }
    if (cur) out.push(cur); return out; }
  function device(text, code, v) { return new Promise(res => { const parts = chunks(text, 180); let i = 0;
    const guard = setTimeout(() => res(true), text.length * 130 + 6000);
    const next = () => { if (stopped || i >= parts.length) { clearTimeout(guard); return res(true); }
      const u = new SpeechSynthesisUtterance(parts[i++]); u.lang = code; if (v) u.voice = v; u.rate = .95; u.onend = next; u.onerror = () => { clearTimeout(guard); res(false); }; S.speak(u); };
    S.cancel(); setTimeout(() => { S.resume(); next(); }, 80); }); }
  function viaOnline(text, code) { return new Promise(res => { const parts = chunks(text, 180), tl = code.split('-')[0]; let i = 0;
    const next = () => { if (stopped || i >= parts.length) return res(true);
      const a = new Audio('https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=' + tl + '&q=' + encodeURIComponent(parts[i++]));
      a.referrerPolicy = 'no-referrer'; audio = a; a.onended = next; a.onerror = () => res(false); a.play().catch(() => res(false)); };
    next(); }); }
  window.VD = {
    online, setOnline: b => localStorage.setItem('vdOnline', b ? '1' : '0'),
    stop() { stopped = true; if (S) S.cancel(); if (audio) audio.pause(); },
    async has(code) { const v = pick(await voices(), code); return v ? { kind: 'device', name: v.name } : online() ? { kind: 'online' } : null; },
    /* resolves 'device' | 'online' | false */
    async speak(text, code) { if (!text) return false; stopped = false; if (audio) { audio.pause(); audio = null; }
      const v = pick(await voices(), code);
      if (v && S) return (await device(text, code, v)) ? 'device' : false;
      if (code.startsWith('en') && S) return (await device(text, code, null)) ? 'device' : false;
      if (online()) return (await viaOnline(text, code)) ? 'online' : false;
      return false; }
  };
})();
