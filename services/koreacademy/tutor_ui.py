"""KoreAcademy tutor UI templates (pure-ASCII HTML/CSS/JS string constants).

Self-contained, dependency-free presentation for the online tutor. The visual
language extends ``ui.py`` (the sovereign dark theme: --bg/--panel/--panel2/
--line/--muted/--text/--accent/--accent2/--gold, and the .wrap/.panel/.card/
.btn/.note classes) with a premium, self-contained chat surface.

All JavaScript uses the native ``fetch`` API only - no third-party scripts. Both
surfaces stream from ``POST /tutor/stream`` (Server-Sent-Events frames) when the
route and the browser support a streaming body, and gracefully fall back to a
single ``POST /tutor/ask`` JSON request otherwise. Both routes are wired by the
orchestrator; this module only renders the client.

Streaming protocol consumed by the client:
    Each content frame:  data: {"delta": "..."}\\n\\n
    Final frame:         data: {"done": true, "citations": [...], "mode": "..."}\\n\\n

Exported constants:
    TUTOR_WIDGET    - a floating "Ask the Tutor" chat widget, safe to inject
                      immediately before ``</body>`` on any page.
    TUTOR_PAGE_BODY - a full-page tutor body (uses .wrap/.panel) for a /tutor
                      route with a larger chat surface. Carries the
                      ``/tutor-page-marker`` comment so the floating widget is
                      not double-injected on the dedicated tutor page.
"""

# --------------------------------------------------------------------------- #
# Floating widget - inject before </body>                                     #
# --------------------------------------------------------------------------- #
TUTOR_WIDGET = """
<style>
#kt-fab{position:fixed;right:22px;bottom:22px;z-index:60;border:none;cursor:pointer;
  display:inline-flex;align-items:center;gap:9px;padding:13px 19px;border-radius:32px;
  font-size:14px;font-weight:800;letter-spacing:.2px;color:#06121f;
  background:linear-gradient(135deg,var(--accent,#6c5ce7),var(--accent2,#00d2a8));
  box-shadow:0 14px 34px rgba(8,12,30,.55),0 0 0 1px rgba(255,255,255,.06) inset;
  transition:transform .18s ease,box-shadow .18s ease,opacity .18s ease}
#kt-fab:hover{transform:translateY(-2px);box-shadow:0 18px 42px rgba(8,12,30,.62)}
#kt-fab:active{transform:translateY(0)}
#kt-fab .kt-spark{width:9px;height:9px;border-radius:50%;background:#06121f;
  box-shadow:0 0 0 4px rgba(6,18,31,.25);animation:ktPulse 2.4s ease-in-out infinite}
@keyframes ktPulse{0%,100%{opacity:.55;transform:scale(.85)}50%{opacity:1;transform:scale(1.15)}}
#kt-panel{position:fixed;right:22px;bottom:88px;z-index:60;width:392px;
  max-width:calc(100vw - 32px);display:none;flex-direction:column;max-height:74vh;
  background:linear-gradient(180deg,rgba(24,34,63,.92),var(--panel,#121a30));
  border:1px solid var(--line,#26315a);border-radius:18px;
  box-shadow:0 30px 80px rgba(2,6,20,.66),0 0 0 1px rgba(108,92,231,.18);
  overflow:hidden;backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);
  animation:ktRise .22s cubic-bezier(.2,.8,.2,1)}
#kt-panel.open{display:flex}
@keyframes ktRise{from{opacity:0;transform:translateY(14px) scale(.98)}to{opacity:1;transform:none}}
.kt-head{position:relative;display:flex;justify-content:space-between;align-items:center;
  padding:15px 17px;border-bottom:1px solid var(--line,#26315a);
  background:linear-gradient(120deg,rgba(108,92,231,.20),rgba(0,210,168,.12))}
.kt-head::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;
  background:linear-gradient(90deg,var(--accent,#6c5ce7),var(--accent2,#00d2a8),transparent)}
.kt-head .kt-brand{display:flex;align-items:center;gap:11px}
.kt-head .kt-orb{width:34px;height:34px;border-radius:11px;flex:0 0 auto;
  background:linear-gradient(135deg,var(--accent,#6c5ce7),var(--accent2,#00d2a8));
  display:flex;align-items:center;justify-content:center;color:#06121f;font-weight:900;
  font-size:15px;box-shadow:0 6px 16px rgba(0,0,0,.4)}
.kt-head .kt-title{font-size:14px;font-weight:800;color:var(--text,#eef2ff);line-height:1.2}
.kt-head .kt-sub{font-size:10px;color:var(--muted,#8d9bc4);text-transform:uppercase;
  letter-spacing:1.4px;margin-top:2px}
.kt-x{background:rgba(255,255,255,.04);border:1px solid var(--line,#26315a);
  color:var(--muted,#8d9bc4);width:30px;height:30px;border-radius:9px;font-size:18px;
  cursor:pointer;line-height:1;transition:color .15s,background .15s}
.kt-x:hover{color:var(--text,#eef2ff);background:rgba(255,255,255,.09)}
.kt-log{flex:1;overflow-y:auto;padding:16px 17px;display:flex;flex-direction:column;gap:13px;
  scrollbar-width:thin;scrollbar-color:var(--line,#26315a) transparent}
.kt-log::-webkit-scrollbar{width:8px}
.kt-log::-webkit-scrollbar-thumb{background:var(--line,#26315a);border-radius:8px}
.kt-msg{font-size:13px;line-height:1.6;padding:11px 14px;border-radius:14px;white-space:pre-wrap;
  word-wrap:break-word;max-width:90%;box-shadow:0 3px 10px rgba(0,0,0,.18);animation:ktIn .2s ease}
@keyframes ktIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.kt-msg.kt-user{align-self:flex-end;color:#06121f;font-weight:600;
  background:linear-gradient(135deg,var(--accent,#6c5ce7),var(--accent2,#00d2a8))}
.kt-msg.kt-bot{align-self:flex-start;background:var(--panel2,#18223f);color:var(--text,#eef2ff);
  border:1px solid var(--line,#26315a);border-left:3px solid var(--accent2,#00d2a8)}
.kt-typing{display:inline-flex;gap:5px;align-items:center;padding:3px 0}
.kt-typing span{width:7px;height:7px;border-radius:50%;background:var(--accent2,#00d2a8);
  opacity:.5;animation:ktDot 1.2s infinite ease-in-out}
.kt-typing span:nth-child(2){animation-delay:.18s}
.kt-typing span:nth-child(3){animation-delay:.36s}
@keyframes ktDot{0%,80%,100%{transform:scale(.7);opacity:.4}40%{transform:scale(1.1);opacity:1}}
.kt-cites{align-self:flex-start;font-size:11px;color:var(--muted,#8d9bc4);display:flex;
  flex-wrap:wrap;gap:6px;align-items:center}
.kt-cite{padding:3px 10px;border-radius:20px;background:rgba(0,210,168,.14);
  color:var(--accent2,#00d2a8);font-weight:700;border:1px solid rgba(0,210,168,.22)}
.kt-mode{align-self:flex-start;font-size:9px;color:var(--muted,#8d9bc4);text-transform:uppercase;
  letter-spacing:1.4px;display:inline-flex;align-items:center;gap:6px}
.kt-mode::before{content:"";width:6px;height:6px;border-radius:50%;
  background:var(--accent2,#00d2a8);box-shadow:0 0 8px var(--accent2,#00d2a8)}
.kt-form{display:flex;gap:9px;padding:13px 15px;border-top:1px solid var(--line,#26315a);
  background:rgba(8,12,30,.35)}
.kt-form input{flex:1;background:var(--panel2,#18223f);border:1px solid var(--line,#26315a);
  border-radius:11px;padding:11px 13px;color:var(--text,#eef2ff);font-size:13px;outline:none;
  transition:border-color .15s,box-shadow .15s}
.kt-form input:focus{border-color:var(--accent,#6c5ce7);
  box-shadow:0 0 0 3px rgba(108,92,231,.25)}
.kt-form button{border:none;cursor:pointer;border-radius:11px;padding:11px 16px;font-weight:800;
  font-size:13px;color:#06121f;transition:opacity .15s,transform .12s;
  background:linear-gradient(135deg,var(--accent,#6c5ce7),var(--accent2,#00d2a8))}
.kt-form button:hover{opacity:.93}
.kt-form button:active{transform:scale(.97)}
.kt-form button:disabled{opacity:.45;cursor:default;transform:none}
</style>
<button id="kt-fab" type="button" onclick="ktToggle()"><span class="kt-spark"></span>Ask the Tutor</button>
<div id="kt-panel" role="dialog" aria-label="KoreAcademy Tutor">
  <div class="kt-head">
    <div class="kt-brand">
      <div class="kt-orb">K</div>
      <div><div class="kt-title">KoreAcademy Tutor</div>
        <div class="kt-sub">Sovereign study assistant</div></div>
    </div>
    <button class="kt-x" type="button" onclick="ktToggle()" aria-label="Close">&times;</button>
  </div>
  <div class="kt-log" id="kt-log">
    <div class="kt-msg kt-bot">Hi - ask me anything about this course, a concept, or what to focus on for the exam.</div>
  </div>
  <form class="kt-form" id="kt-form" onsubmit="return ktSend(event)">
    <input id="kt-input" type="text" autocomplete="off" placeholder="Ask a question..." />
    <button id="kt-go" type="submit">Send</button>
  </form>
</div>
<script>
(function(){
  function courseId(){
    var b=document.body;
    if(b&&b.getAttribute('data-course-id')) return b.getAttribute('data-course-id');
    var m=location.pathname.match(/\\/course\\/([^\\/?#]+)/);
    return m?m[1]:'';
  }
  function el(id){return document.getElementById(id);}
  function esc(s){var d=document.createElement('div');d.textContent=s==null?'':String(s);return d.innerHTML;}
  function scroll(){var log=el('kt-log');if(log)log.scrollTop=log.scrollHeight;}
  window.ktToggle=function(){
    var p=el('kt-panel');p.classList.toggle('open');
    if(p.classList.contains('open')){var i=el('kt-input');if(i)i.focus();}
  };
  function add(cls,html){
    var log=el('kt-log');var d=document.createElement('div');
    d.className='kt-msg '+cls;d.innerHTML=html;log.appendChild(d);scroll();return d;
  }
  function typing(node){
    node.innerHTML='<span class="kt-typing"><span></span><span></span><span></span></span>';
  }
  function addCites(list){
    if(!list||!list.length)return;
    var log=el('kt-log');var wrap=document.createElement('div');wrap.className='kt-cites';
    wrap.appendChild(document.createTextNode('Sources: '));
    for(var i=0;i<list.length;i++){var c=document.createElement('span');
      c.className='kt-cite';c.innerHTML=esc(list[i]);wrap.appendChild(c);}
    log.appendChild(wrap);scroll();
  }
  function addMode(mode,model){
    if(!mode)return;var log=el('kt-log');var d=document.createElement('div');
    d.className='kt-mode';d.textContent=mode==='llm'?('AI tutor'+(model?(' ('+model+')'):'')):'Offline study mode';
    log.appendChild(d);scroll();
  }
  // Try the streaming SSE endpoint. Calls onDelta(text) per chunk, onFinal(obj)
  // once, and onFail() ONLY when nothing was rendered (so the caller can fall
  // back to the JSON endpoint without duplicating already-shown content).
  function streamAsk(q,cid,onDelta,onFinal,onFail){
    var rendered=false;var finalObj=null;
    if(!window.fetch||!window.ReadableStream||!window.TextDecoder){onFail();return;}
    fetch('/tutor/stream',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:q,course_id:cid})})
    .then(function(resp){
      if(!resp.ok||!resp.body||!resp.body.getReader){throw new Error('no-stream');}
      var reader=resp.body.getReader();var dec=new TextDecoder();var buf='';
      function pump(){
        return reader.read().then(function(res){
          if(res.done){
            if(!rendered){throw new Error('empty-stream');}
            onFinal(finalObj);return;
          }
          buf+=dec.decode(res.value,{stream:true});
          var idx;
          while((idx=buf.indexOf('\\n\\n'))>=0){
            var frame=buf.slice(0,idx);buf=buf.slice(idx+2);
            var line=frame.replace(/^\\s+/,'');
            if(line.indexOf('data:')!==0)continue;
            var payload=line.slice(5).replace(/^\\s+/,'').replace(/\\s+$/,'');
            if(!payload)continue;
            var obj;try{obj=JSON.parse(payload);}catch(e){continue;}
            if(obj.done){finalObj=obj;rendered=true;}
            else if(obj.delta!=null){rendered=true;onDelta(String(obj.delta));}
          }
          return pump();
        });
      }
      return pump();
    })
    .catch(function(){
      if(rendered){onFinal(finalObj);}else{onFail();}
    });
  }
  function jsonAsk(q,cid,pending,finish){
    fetch('/tutor/ask',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:q,course_id:cid})})
      .then(function(r){return r.json();})
      .then(function(d){
        pending.innerHTML=esc((d&&d.answer)||'Sorry, I could not answer that right now.');
        addMode(d&&d.mode,d&&d.model);addCites(d&&d.citations);
      })
      .catch(function(){
        pending.innerHTML=esc('The tutor is unavailable right now. Please review the course lessons and try again.');
      })
      .then(finish);
  }
  window.ktSend=function(ev){
    ev.preventDefault();
    var input=el('kt-input');var go=el('kt-go');
    var q=(input.value||'').trim();if(!q)return false;
    var cid=courseId();
    add('kt-user',esc(q));input.value='';go.disabled=true;
    var pending=add('kt-bot','');typing(pending);
    var started=false;
    function finish(){go.disabled=false;input.focus();scroll();}
    streamAsk(q,cid,
      function(delta){if(!started){pending.textContent='';started=true;}
        pending.textContent+=delta;scroll();},
      function(fin){if(!started)pending.textContent='';
        if(fin){addMode(fin.mode);addCites(fin.citations);}finish();},
      function(){jsonAsk(q,cid,pending,finish);}
    );
    return false;
  };
})();
</script>
"""


# --------------------------------------------------------------------------- #
# Full-page tutor body - for a dedicated /tutor route                         #
# The /tutor-page-marker comment keeps the floating widget from being         #
# double-injected on this page (app.py skips injection when the marker is     #
# present in the rendered body).                                              #
# --------------------------------------------------------------------------- #
TUTOR_PAGE_BODY = """
<!--/tutor-page-marker-->
<style>
.ktp-shell{display:flex;flex-direction:column;gap:14px}
.ktp-hero-badge{display:inline-flex;align-items:center;gap:8px;font-size:11px;font-weight:800;
  letter-spacing:1.4px;text-transform:uppercase;color:var(--accent2,#00d2a8);
  padding:6px 12px;border-radius:20px;background:rgba(0,210,168,.10);
  border:1px solid rgba(0,210,168,.22);margin-bottom:12px}
.ktp-hero-badge::before{content:"";width:7px;height:7px;border-radius:50%;
  background:var(--accent2,#00d2a8);box-shadow:0 0 10px var(--accent2,#00d2a8)}
#ktp-log{display:flex;flex-direction:column;gap:14px;min-height:300px;max-height:58vh;
  overflow-y:auto;padding:8px 4px 12px;scrollbar-width:thin;
  scrollbar-color:var(--line,#26315a) transparent}
#ktp-log::-webkit-scrollbar{width:9px}
#ktp-log::-webkit-scrollbar-thumb{background:var(--line,#26315a);border-radius:9px}
.ktp-bubble{max-width:80%;white-space:pre-wrap;word-wrap:break-word;padding:13px 17px;
  border-radius:16px;font-size:14px;line-height:1.65;border:1px solid var(--line,#26315a);
  box-shadow:0 4px 14px rgba(0,0,0,.2);animation:ktpIn .2s ease}
@keyframes ktpIn{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:none}}
.ktp-bubble.user{align-self:flex-end;color:#06121f;font-weight:600;border:none;
  background:linear-gradient(135deg,var(--accent,#6c5ce7),var(--accent2,#00d2a8))}
.ktp-bubble.bot{align-self:flex-start;background:var(--panel2,#18223f);color:var(--text,#eef2ff);
  border-left:3px solid var(--accent2,#00d2a8)}
.ktp-typing{display:inline-flex;gap:6px;align-items:center}
.ktp-typing span{width:8px;height:8px;border-radius:50%;background:var(--accent2,#00d2a8);
  opacity:.5;animation:ktpDot 1.2s infinite ease-in-out}
.ktp-typing span:nth-child(2){animation-delay:.18s}
.ktp-typing span:nth-child(3){animation-delay:.36s}
@keyframes ktpDot{0%,80%,100%{transform:scale(.7);opacity:.4}40%{transform:scale(1.1);opacity:1}}
.ktp-meta{align-self:flex-start;font-size:11px;color:var(--muted,#8d9bc4);display:flex;
  flex-wrap:wrap;gap:7px;align-items:center}
.ktp-meta .ktp-tag{text-transform:uppercase;letter-spacing:1.2px;display:inline-flex;
  align-items:center;gap:6px;font-weight:700}
.ktp-meta .ktp-tag::before{content:"";width:6px;height:6px;border-radius:50%;
  background:var(--accent2,#00d2a8);box-shadow:0 0 8px var(--accent2,#00d2a8)}
.ktp-meta .ktp-cite{padding:3px 10px;border-radius:20px;background:rgba(0,210,168,.14);
  color:var(--accent2,#00d2a8);font-weight:700;border:1px solid rgba(0,210,168,.22)}
.ktp-controls{display:flex;gap:12px;margin-top:18px;flex-wrap:wrap}
.ktp-controls input{background:var(--panel2,#18223f);border:1px solid var(--line,#26315a);
  border-radius:11px;padding:12px 15px;color:var(--text,#eef2ff);font-size:14px;outline:none;
  transition:border-color .15s,box-shadow .15s}
.ktp-controls input:focus{border-color:var(--accent,#6c5ce7);
  box-shadow:0 0 0 3px rgba(108,92,231,.25)}
#ktp-course{flex:0 0 240px}
#ktp-input{flex:1;min-width:220px}
</style>
<div class="wrap">
  <div class="hero">
    <span class="ktp-hero-badge">Sovereign Study Assistant</span>
    <h1>KoreAcademy Tutor</h1>
    <p>Ask about any concept across the KoreNet stack - settlement, ledger,
       compliance, banking, platform, AI fleet, security and the business suite.
       Answers are grounded in the course lessons and KoreNet doctrine, stream
       in live where supported, and the tutor never invents financial or
       operational values.</p>
  </div>

  <div class="note">Tip: enter a course id (or open a course first) and the tutor
    will ground its answers in that course's lessons and cite them by title.</div>

  <div class="panel">
    <h2>Conversation</h2>
    <div id="ktp-log">
      <div class="ktp-bubble bot">
        Ask me anything about your course. I will answer from the lesson material
        and point you to the lessons to review.
      </div>
    </div>
    <form class="ktp-controls" id="ktp-form" onsubmit="return ktpSend(event)">
      <input id="ktp-course" type="text" placeholder="Course id (optional, e.g. ssp-101)" autocomplete="off" />
      <input id="ktp-input" type="text" placeholder="Type your question..." autocomplete="off" />
      <button class="btn primary" id="ktp-go" type="submit">Ask</button>
    </form>
  </div>
</div>
<script>
(function(){
  function el(id){return document.getElementById(id);}
  function esc(s){var d=document.createElement('div');d.textContent=s==null?'':String(s);return d.innerHTML;}
  function scroll(){var log=el('ktp-log');if(log)log.scrollTop=log.scrollHeight;}
  function bubble(side,html){
    var log=el('ktp-log');var d=document.createElement('div');
    d.className='ktp-bubble '+(side==='user'?'user':'bot');
    d.innerHTML=html;log.appendChild(d);scroll();return d;
  }
  function typing(node){
    node.innerHTML='<span class="ktp-typing"><span></span><span></span><span></span></span>';
  }
  function meta(mode,model,cites){
    var log=el('ktp-log');var d=document.createElement('div');d.className='ktp-meta';
    var label=mode==='llm'?('AI tutor'+(model?(' ('+model+')'):'')):'Offline study mode';
    var tag=document.createElement('span');tag.className='ktp-tag';tag.textContent=label;d.appendChild(tag);
    if(cites&&cites.length){
      for(var i=0;i<cites.length;i++){var c=document.createElement('span');
        c.className='ktp-cite';c.innerHTML=esc(cites[i]);d.appendChild(c);}
    }
    log.appendChild(d);scroll();
  }
  function streamAsk(q,cid,onDelta,onFinal,onFail){
    var rendered=false;var finalObj=null;
    if(!window.fetch||!window.ReadableStream||!window.TextDecoder){onFail();return;}
    fetch('/tutor/stream',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:q,course_id:cid})})
    .then(function(resp){
      if(!resp.ok||!resp.body||!resp.body.getReader){throw new Error('no-stream');}
      var reader=resp.body.getReader();var dec=new TextDecoder();var buf='';
      function pump(){
        return reader.read().then(function(res){
          if(res.done){
            if(!rendered){throw new Error('empty-stream');}
            onFinal(finalObj);return;
          }
          buf+=dec.decode(res.value,{stream:true});
          var idx;
          while((idx=buf.indexOf('\\n\\n'))>=0){
            var frame=buf.slice(0,idx);buf=buf.slice(idx+2);
            var line=frame.replace(/^\\s+/,'');
            if(line.indexOf('data:')!==0)continue;
            var payload=line.slice(5).replace(/^\\s+/,'').replace(/\\s+$/,'');
            if(!payload)continue;
            var obj;try{obj=JSON.parse(payload);}catch(e){continue;}
            if(obj.done){finalObj=obj;rendered=true;}
            else if(obj.delta!=null){rendered=true;onDelta(String(obj.delta));}
          }
          return pump();
        });
      }
      return pump();
    })
    .catch(function(){
      if(rendered){onFinal(finalObj);}else{onFail();}
    });
  }
  function jsonAsk(q,cid,pending,finish){
    fetch('/tutor/ask',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:q,course_id:cid})})
      .then(function(r){return r.json();})
      .then(function(d){
        pending.innerHTML=esc((d&&d.answer)||'Sorry, I could not answer that right now.');
        meta(d&&d.mode,d&&d.model,d&&d.citations);
      })
      .catch(function(){
        pending.innerHTML=esc('The tutor is unavailable right now. Please review the course lessons and try again.');
      })
      .then(finish);
  }
  window.ktpSend=function(ev){
    ev.preventDefault();
    var input=el('ktp-input');var go=el('ktp-go');
    var q=(input.value||'').trim();if(!q)return false;
    var cid=(el('ktp-course').value||'').trim();
    bubble('user',esc(q));input.value='';go.disabled=true;
    var pending=bubble('bot','');typing(pending);
    var started=false;
    function finish(){go.disabled=false;input.focus();scroll();}
    streamAsk(q,cid,
      function(delta){if(!started){pending.textContent='';started=true;}
        pending.textContent+=delta;scroll();},
      function(fin){if(!started)pending.textContent='';
        if(fin){meta(fin.mode,null,fin.citations);}finish();},
      function(){jsonAsk(q,cid,pending,finish);}
    );
    return false;
  };
})();
</script>
"""
