const $ = (selector) => document.querySelector(selector);
const state = {socket:null, authorized:false, code:null, lastFrameAt:0, lastMoveAt:0, imageUrl:null};

function setPill(label, connected=false){const pill=$("#connection-pill");pill.classList.toggle("connected",connected);pill.querySelector("b").textContent=label;}
function setText(selector,value){$(selector).textContent=value;}
function setOverlay(visible){$("#consent-overlay").classList.toggle("hidden",!visible);}
function wsUrl(code){const protocol=location.protocol==="https:"?"wss:":"ws:";return `${protocol}//${location.host}/ws/viewer/${code}`;}
function send(payload){if(state.socket?.readyState===WebSocket.OPEN&&state.authorized){state.socket.send(JSON.stringify(payload));}}
function resetSession(message="Aucun poste connecté"){
  state.authorized=false;state.code=null;
  if(state.imageUrl){URL.revokeObjectURL(state.imageUrl);state.imageUrl=null;}
  $("#remote-screen").style.display="none";$("#screen-placeholder").style.display="block";$("#screen-frame").classList.remove("authorized");
  setOverlay(false);setPill("Déconnecté",false);setText("#session-title",message);setText("#control-status","Désactivé");setText("#stream-status","Inactif");setText("#session-status","Non démarrée");setText("#latency","En attente");$("#disconnect").disabled=true;
}

$("#connect-form").addEventListener("submit",event=>{
  event.preventDefault();const code=$("#session-code").value.trim();if(!/^\d{6}$/.test(code)){alert("Le code doit contenir exactement six chiffres.");return;}
  if(state.socket){state.socket.close();}
  state.code=code;state.socket=new WebSocket(wsUrl(code));state.socket.binaryType="arraybuffer";
  setPill("Connexion…",false);setText("#session-title",`Session ${code}`);setText("#session-status","Connexion au relais");$("#disconnect").disabled=false;
  state.socket.onopen=()=>{setPill("Autorisation requise",false);setText("#session-status","Demande envoyée");setOverlay(true);};
  state.socket.onmessage=event=>{
    if(typeof event.data==="string"){
      let payload;try{payload=JSON.parse(event.data);}catch{return;}
      if(payload.type==="waiting_for_consent"){setOverlay(true);setPill("En attente d'accord",false);}
      else if(payload.type==="authorized"){
        state.authorized=true;setOverlay(false);setPill("Connecté",true);setText("#control-status","Autorisé");setText("#stream-status","Réception en cours");setText("#session-status",`Code ${code}`);$("#screen-frame").classList.add("authorized");$("#screen-frame").focus();
      }else if(["rejected","stopped","host_disconnected","error"].includes(payload.type)){
        alert(payload.message||"La session distante est terminée.");state.socket?.close();
      }
      return;
    }
    if(!state.authorized)return;
    const blob=new Blob([event.data],{type:"image/png"});const url=URL.createObjectURL(blob);const image=$("#remote-screen");
    image.onload=()=>{if(state.imageUrl)URL.revokeObjectURL(state.imageUrl);state.imageUrl=url;};image.src=url;image.style.display="block";$("#screen-placeholder").style.display="none";
    const now=performance.now();if(state.lastFrameAt){const interval=now-state.lastFrameAt;setText("#latency",`${Math.round(interval)} ms entre images`);}state.lastFrameAt=now;
  };
  state.socket.onerror=()=>setPill("Erreur de connexion",false);
  state.socket.onclose=()=>{state.socket=null;resetSession("Session terminée");};
});

$("#disconnect").addEventListener("click",()=>{state.socket?.close();});
const frame=$("#screen-frame");
function normalizedPosition(event){const rect=$("#remote-screen").getBoundingClientRect();if(rect.width===0||rect.height===0)return null;return{x:Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width)),y:Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height))};}
frame.addEventListener("pointermove",event=>{if(!state.authorized)return;const now=performance.now();if(now-state.lastMoveAt<30)return;state.lastMoveAt=now;const pos=normalizedPosition(event);if(pos)send({type:"mouse_move",...pos});});
frame.addEventListener("pointerdown",event=>{if(!state.authorized)return;frame.focus();event.preventDefault();const buttons={0:"left",1:"middle",2:"right"};if(buttons[event.button])send({type:"mouse_button",button:buttons[event.button],action:"down"});});
frame.addEventListener("pointerup",event=>{if(!state.authorized)return;event.preventDefault();const buttons={0:"left",1:"middle",2:"right"};if(buttons[event.button])send({type:"mouse_button",button:buttons[event.button],action:"up"});});
frame.addEventListener("contextmenu",event=>event.preventDefault());
frame.addEventListener("wheel",event=>{if(!state.authorized)return;event.preventDefault();send({type:"wheel",delta:event.deltaY<0?1:-1});},{passive:false});
frame.addEventListener("keydown",event=>{if(!state.authorized)return;if(!/^[A-Za-z0-9]+$/.test(event.code))return;event.preventDefault();send({type:"key_down",code:event.code});});
frame.addEventListener("keyup",event=>{if(!state.authorized)return;if(!/^[A-Za-z0-9]+$/.test(event.code))return;event.preventDefault();send({type:"key_up",code:event.code});});
resetSession();
