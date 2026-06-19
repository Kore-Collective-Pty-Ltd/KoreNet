"""KoreAcademy tutor UI templates (pure-ASCII HTML/CSS/JS string constants).

Self-contained, dependency-free presentation for the online tutor. The visual
language matches ``ui.py`` (the sovereign dark theme: --bg/--panel/--panel2/
--line/--muted/--text/--accent/--accent2/--gold, and the .wrap/.panel/.card/
.btn/.note classes).

All JavaScript uses the native ``fetch`` API only - no third-party scripts.
Both surfaces POST JSON ``{question, course_id}`` to ``POST /tutor/ask`` (the
route is wired by the orchestrator) and render ``answer`` + ``citations`` from
the JSON response.

Exported constants:
    TUTOR_WIDGET    - a floating "Ask the Tutor" chat widget, safe to inject
                      immediately before ``</body>`` on any page.
    TUTOR_PAGE_BODY - a full-page tutor body (uses .wrap/.panel) for a /tutor
                      route with a larger chat surface.
"""

# --------------------------------------------------------------------------- #
# Floating widget - inject before </body>                                     #
# --------------------------------------------------------------------------- #
TUTOR_WIDGET = """
<style>
#kt-fab{position:fixed;right:22px;bottom:22px;z-index:60;border:none;cursor:pointer;
  padding:13px 18px;border-radius:30px;font-size:14px;font-weight:800;color:#06121f;
  background:linear-gradient(135deg,var(--accent,#6c5ce7),var(--accent2,#00d2a8));
  box-shadow:0 12px 30px rgba(0,0,0,.45)}
#kt-fab:hover{opacity:.93}
#kt-panel{position:fixed;right:22px;bottom:84px;z-index:60;width:380px;max-width:calc(100vw - 32px);
  display:none;flex-direction:column;max-height:72vh;
  background:var(--panel,#121a30);border:1px solid var(--line,#26315a);border-radius:16px;
  box-shadow:0 24px 64px rgba(0,0,0,.55);overflow:hidden}
#kt-panel.open{display:flex}
.kt-head{display:flex;justify-content:space-between;align-items:center;padding:14px 16px;
  border-bottom:1px solid var(--line,#26315a)}
.kt-head .kt-title{font-size:14px;font-weight:800;color:var(--text,#eef2ff)}
.kt-head .kt-sub{font-size:11px;color:var(--muted,#8d9bc4);text-transform:uppercase;letter-spacing:1px}
.kt-x{background:none;border:none;color:var(--muted,#8d9bc4);font-size:20px;cursor:pointer;line-height:1}
.kt-log{flex:1;overflow-y:auto;padding:14px 16px;display:flex;flex-direction:column;gap:12px}
.kt-msg{font-size:13px;line-height:1.55;padding:10px 13px;border-radius:12px;white-space:pre-wrap;
  word-wrap:break-word}
.kt-msg.kt-user{align-self:flex-end;background:rgba(108,92,231,.18);color:var(--text,#eef2ff);
  border:1px solid var(--line,#26315a)}
.kt-msg.kt-bot{align-self:flex-start;background:var(--panel2,#18223f);color:var(--muted,#8d9bc4);
  border:1px solid var(--line,#26315a)}
.kt-cites{align-self:flex-start;font-size:11px;color:var(--muted,#8d9bc4);display:flex;flex-wrap:wrap;gap:6px}
.kt-cite{padding:3px 9px;border-radius:20px;background:rgba(0,210,168,.14);color:var(--accent2,#00d2a8);
  font-weight:700}
.kt-mode{align-self:flex-start;font-size:10px;color:var(--muted,#8d9bc4);text-transform:uppercase;
  letter-spacing:1px}
.kt-form{display:flex;gap:8px;padding:12px 14px;border-top:1px solid var(--line,#26315a)}
.kt-form input{flex:1;background:var(--panel2,#18223f);border:1px solid var(--line,#26315a);
  border-radius:10px;padding:10px 12px;color:var(--text,#eef2ff);font-size:13px;outline:none}
.kt-form button{border:none;cursor:pointer;border-radius:10px;padding:10px 14px;font-weight:800;
  font-size:13px;color:#06121f;background:linear-gradient(135deg,var(--accent,#6c5ce7),var(--accent2,#00d2a8))}
.kt-form button:disabled{opacity:.5;cursor:default}
</style>
<button id="kt-fab" type="button" onclick="ktToggle()">Ask the Tutor</button>
<div id="kt-panel" role="dialog" aria-label="KoreAcademy Tutor">
  <div class="kt-head">
    <div><div class="kt-title">KoreAcademy Tutor</div>
      <div class="kt-sub">Sovereign study assistant</div></div>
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
  window.ktToggle=function(){
    var p=el('kt-panel');p.classList.toggle('open');
    if(p.classList.contains('open')){var i=el('kt-input');if(i)i.focus();}
  };
  function add(cls,text){
    var log=el('kt-log');var d=document.createElement('div');
    d.className='kt-msg '+cls;d.innerHTML=esc(text);log.appendChild(d);
    log.scrollTop=log.scrollHeight;return d;
  }
  function addCites(list){
    if(!list||!list.length)return;
    var log=el('kt-log');var wrap=document.createElement('div');wrap.className='kt-cites';
    wrap.appendChild(document.createTextNode('Sources: '));
    for(var i=0;i<list.length;i++){var c=document.createElement('span');
      c.className='kt-cite';c.innerHTML=esc(list[i]);wrap.appendChild(c);}
    log.appendChild(wrap);log.scrollTop=log.scrollHeight;
  }
  function addMode(mode,model){
    if(!mode)return;var log=el('kt-log');var d=document.createElement('div');
    d.className='kt-mode';d.textContent=mode==='llm'?('AI tutor ('+(model||'model')+')'):'Offline study mode';
    log.appendChild(d);log.scrollTop=log.scrollHeight;
  }
  window.ktSend=function(ev){
    ev.preventDefault();
    var input=el('kt-input');var go=el('kt-go');
    var q=(input.value||'').trim();if(!q)return false;
    add('kt-user',q);input.value='';go.disabled=true;
    var pending=add('kt-bot','');
    function finish(d){
      pending.innerHTML=esc((d&&d.answer)||'Sorry, I could not answer that right now.');
      addMode(d&&d.mode,d&&d.model);addCites(d&&d.citations);
      go.disabled=false;input.focus();
    }
    function askJson(){
      fetch('/tutor/ask',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({question:q,course_id:courseId()})})
        .then(function(r){return r.json();}).then(finish)
        .catch(function(){
          pending.innerHTML=esc('The tutor is unavailable right now. Please review the course lessons and try again.');
          go.disabled=false;input.focus();
        });
    }
    fetch('/tutor/stream',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:q,course_id:courseId()})})
      .then(function(r){
        if(!r.ok||!r.body){askJson();return;}
        var reader=r.body.getReader();var dec=new TextDecoder();var buf='';var text='';
        function pump(){
          return reader.read().then(function(res){
            if(res.done){
              if(!text) askJson();
              else finish({answer:text,citations:[],mode:'stream'});
              return;
            }
            buf+=dec.decode(res.value,{stream:true});
            var parts=buf.split('\\n\\n');buf=parts.pop();
            for(var i=0;i<parts.length;i++){
              var line=parts[i].trim();
              if(line.indexOf('data:')!==0) continue;
              try{
                var d=JSON.parse(line.slice(5).trim());
                if(d.delta){text+=d.delta;pending.innerHTML=esc(text);}
                if(d.done){finish({answer:text,citations:d.citations||[],mode:d.mode||'stream'});return;}
              }catch(e){}
            }
            return pump();
          });
        }
        return pump();
      })
      .catch(askJson);
    return false;
  };
})();
</script>
"""


# --------------------------------------------------------------------------- #
# Full-page tutor body - for a dedicated /tutor route                         #
# --------------------------------------------------------------------------- #
TUTOR_PAGE_BODY = """
<div class="wrap">
  <div class="hero">
    <h1>KoreAcademy Tutor</h1>
    <p>Your sovereign study assistant. Ask about any concept across the KoreNet
       stack - settlement, ledger, compliance, banking, platform, AI fleet,
       security and the business suite. Answers are grounded in the course
       lessons and KoreNet doctrine; the tutor never invents financial or
       operational values.</p>
  </div>

  <div class="note">Tip: open a course first and the tutor will ground its
    answers in that course's lessons and cite them by title.</div>

  <div class="panel">
    <h2>Conversation</h2>
    <div id="ktp-log" style="display:flex;flex-direction:column;gap:14px;
      min-height:280px;max-height:56vh;overflow-y:auto;padding:6px 2px 10px">
      <div class="note good" style="margin:0;align-self:flex-start;max-width:80%">
        Ask me anything about your course. I will answer from the lesson material
        and point you to the lessons to review.
      </div>
    </div>
    <form id="ktp-form" onsubmit="return ktpSend(event)"
      style="display:flex;gap:12px;margin-top:18px;flex-wrap:wrap">
      <input id="ktp-course" type="text" placeholder="Course id (optional, e.g. ssp-101)"
        autocomplete="off"
        style="flex:0 0 240px;background:var(--panel2);border:1px solid var(--line);
        border-radius:10px;padding:11px 14px;color:var(--text);font-size:14px;outline:none" />
      <input id="ktp-input" type="text" placeholder="Type your question..." autocomplete="off"
        style="flex:1;min-width:220px;background:var(--panel2);border:1px solid var(--line);
        border-radius:10px;padding:11px 14px;color:var(--text);font-size:14px;outline:none" />
      <button class="btn primary" id="ktp-go" type="submit">Ask</button>
    </form>
  </div>
</div>
<script>
(function(){
  function el(id){return document.getElementById(id);}
  function esc(s){var d=document.createElement('div');d.textContent=s==null?'':String(s);return d.innerHTML;}
  function bubble(side,text){
    var log=el('ktp-log');var d=document.createElement('div');
    d.style.maxWidth='80%';d.style.whiteSpace='pre-wrap';d.style.wordWrap='break-word';
    d.style.padding='12px 16px';d.style.borderRadius='14px';d.style.fontSize='14px';
    d.style.lineHeight='1.6';d.style.border='1px solid var(--line)';
    if(side==='user'){d.style.alignSelf='flex-end';d.style.background='rgba(108,92,231,.18)';
      d.style.color='var(--text)';}
    else{d.style.alignSelf='flex-start';d.style.background='var(--panel2)';d.style.color='var(--muted)';}
    d.innerHTML=esc(text);log.appendChild(d);log.scrollTop=log.scrollHeight;return d;
  }
  function meta(side,mode,model,cites){
    var log=el('ktp-log');var d=document.createElement('div');
    d.style.alignSelf='flex-start';d.style.fontSize='11px';d.style.color='var(--muted)';
    d.style.display='flex';d.style.flexWrap='wrap';d.style.gap='6px';d.style.alignItems='center';
    var label=mode==='llm'?('AI tutor ('+(model||'model')+')'):'Offline study mode';
    var tag=document.createElement('span');tag.textContent=label;
    tag.style.textTransform='uppercase';tag.style.letterSpacing='1px';d.appendChild(tag);
    if(cites&&cites.length){
      for(var i=0;i<cites.length;i++){var c=document.createElement('span');
        c.innerHTML=esc(cites[i]);c.style.padding='3px 9px';c.style.borderRadius='20px';
        c.style.background='rgba(0,210,168,.14)';c.style.color='var(--accent2)';
        c.style.fontWeight='700';d.appendChild(c);}
    }
    log.appendChild(d);log.scrollTop=log.scrollHeight;
  }
  window.ktpSend=function(ev){
    ev.preventDefault();
    var input=el('ktp-input');var go=el('ktp-go');
    var q=(input.value||'').trim();if(!q)return false;
    var cid=(el('ktp-course').value||'').trim();
    bubble('user',q);input.value='';go.disabled=true;
    var pending=bubble('bot','');
    function finish(d){
      pending.innerHTML=esc((d&&d.answer)||'Sorry, I could not answer that right now.');
      meta('bot',d&&d.mode,d&&d.model,d&&d.citations);
      go.disabled=false;input.focus();
    }
    function askJson(){
      fetch('/tutor/ask',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({question:q,course_id:cid})})
        .then(function(r){return r.json();}).then(finish)
        .catch(function(){
          pending.innerHTML=esc('The tutor is unavailable right now. Please review the course lessons and try again.');
          go.disabled=false;input.focus();
        });
    }
    fetch('/tutor/stream',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:q,course_id:cid})})
      .then(function(r){
        if(!r.ok||!r.body){askJson();return;}
        var reader=r.body.getReader();var dec=new TextDecoder();var buf='';var text='';
        function pump(){
          return reader.read().then(function(res){
            if(res.done){
              if(!text) askJson();
              else finish({answer:text,citations:[],mode:'stream'});
              return;
            }
            buf+=dec.decode(res.value,{stream:true});
            var parts=buf.split('\\n\\n');buf=parts.pop();
            for(var i=0;i<parts.length;i++){
              var line=parts[i].trim();
              if(line.indexOf('data:')!==0) continue;
              try{
                var d=JSON.parse(line.slice(5).trim());
                if(d.delta){text+=d.delta;pending.innerHTML=esc(text);}
                if(d.done){finish({answer:text,citations:d.citations||[],mode:d.mode||'stream'});return;}
              }catch(e){}
            }
            return pump();
          });
        }
        return pump();
      })
      .catch(askJson);
    return false;
  };
})();
</script>
"""
