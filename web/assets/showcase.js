/* 쇼케이스 pane: the public Live2D characters inside the signed-in app. The live player and the
 * loading bar come from landing.js; shell helpers ($, node, api, url, toast) from team.html. */
let showcasePlayer=null,showcaseItems=[],showcaseToken=null;
async function loadShowcase(){
  if(!showcasePlayer){
    showcasePlayer=createLivePlayer($('showStage'),$('showPlayer'));
    new IntersectionObserver(([entry])=>setLiveActive(showcasePlayer,entry.isIntersecting)).observe($('showStage'));
  }
  try{showcaseItems=(await api('api/public-live2d')).items}catch(error){toast(error.message,{tone:'danger'});return}
  $('showEmpty').hidden=showcaseItems.length>0;$('showBody').hidden=!showcaseItems.length;
  $('showList').replaceChildren(...showcaseItems.map(item=>{
    const button=node('button',undefined,'show-pick'),img=node('img');
    button.type='button';button.dataset.token=item.token;img.src=url(item.preview);img.alt='';img.loading='lazy';
    button.append(img,node('b',item.title));button.onclick=()=>pickShowcase(item);
    return button;
  }));
  if(showcaseItems.length)pickShowcase(showcaseItems.find(item=>item.token===showcaseToken)||showcaseItems[0]);
}
function pickShowcase(item){
  $('showName').textContent=item.title;$('showOpen').href=url(item.url);
  for(const button of $('showList').children)button.setAttribute('aria-current',String(button.dataset.token===item.token));
  if(showcaseToken===item.token&&showcasePlayer.stage.classList.contains('is-live'))return;
  showcaseToken=item.token;loadLivePlayer(showcasePlayer,item);
}
