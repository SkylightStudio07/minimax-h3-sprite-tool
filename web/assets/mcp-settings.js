/* Account-owned, one-time-show MCP keys. Never persisted in browser storage. */
(()=>{
 let bound=false,endpoint='';
 const el=id=>document.getElementById(id);
 function hideSecret(){el('mcpTokenConfig').value='';el('mcpTokenSecret').hidden=true}
 async function load(){
  if(!el('mcpTokenRows'))return;
  if(!bound){
   bound=true;
   el('mcpHideSecret').onclick=hideSecret;
   el('mcpCopyConfig').onclick=()=>withBusy(el('mcpCopyConfig'),async()=>{
    await navigator.clipboard.writeText(el('mcpTokenConfig').value);toast('MCP 설정을 복사했습니다.',{tone:'success'});
   });
   el('mcpTokenForm').onsubmit=e=>{
    e.preventDefault();withBusy(e.submitter,async()=>{
     hideSecret();
     try{
      const result=await api('api/me/mcp-tokens',{name:el('mcpTokenName').value,days:Number(el('mcpTokenDays').value),allowGeneration:el('mcpAllowGeneration').checked});
      el('mcpTokenConfig').value=JSON.stringify({mcpServers:{spriteLab:{url:endpoint,headers:{Authorization:'Bearer '+result.token}}}},null,2);
      el('mcpTokenSecret').hidden=false;el('mcpTokenStatus').textContent='연결키를 만들었어요. 설정을 복사한 뒤 연결할 AI 앱에 등록하세요.';
      await load();
     }catch(error){el('mcpTokenStatus').textContent=error.message}
    });
   };
   window.addEventListener('hashchange',()=>{if(location.hash!=='#/my/settings')hideSecret()});
  }
  try{
   const result=await api('api/me/mcp-tokens');endpoint=result.endpoint;el('mcpEndpoint').value=endpoint;
   const active=result.tokens.filter(t=>!t.revoked&&t.expires*1000>Date.now());
   if(!active.length){el('mcpTokenRows').textContent='사용 중인 연결이 없어요.';return}
   el('mcpTokenRows').replaceChildren(...active.map(token=>{
    const row=node('div',undefined,'detail-row'),text=node('div',undefined,'detail-row__text');
    text.append(node('b',token.name),node('span',`${token.scopes.includes('sprites:write')?'생성·조회':'조회만'} · ${fmtDate(token.expires)} 만료`));
    const revoke=actionButton('연결 해제','ui-btn ui-btn--danger ui-btn--sm');
    revoke.onclick=()=>withBusy(revoke,async()=>{
     await api('api/me/mcp-tokens/'+encodeURIComponent(token.id)+'/revoke',{});hideSecret();await load();el('mcpTokenStatus').textContent='연결을 해제했습니다.';
    });
    row.append(text,revoke);return row;
   }));
  }catch(error){el('mcpTokenStatus').textContent=error.message}
 }
 window.loadMcpTokens=load;
})();
