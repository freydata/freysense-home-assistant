/* Local admin panel. All dynamic strings are DOM text, never raw HTML. */
const style = `
:host{display:block;min-height:100dvh;color:var(--primary-text-color);font-family:var(--paper-font-body1_-_font-family,system-ui);background:var(--primary-background-color)}
*{box-sizing:border-box}input[type=checkbox]{min-height:20px;margin:4px}main{max-width:836px;margin:auto;padding:24px 24px 72px}header{background:#07272e;color:#fff;padding:24px;border-radius:22px;display:flex;align-items:center;gap:16px;position:relative;overflow:hidden}
header:after{content:"";display:block;width:40px;height:40px;flex-shrink:0;border-radius:50%;box-shadow:-11px 6px #fff3cc;transform:translate(8px,-5px)}
ha-menu-button:empty{--mdc-icon-button-size:44px}header ha-menu-button{color:white;--app-header-text-color:#fff}
h1,h2,h3{letter-spacing:-.02em;overflow-wrap:anywhere}button,input,select{min-height:44px}
.device{padding:16px 0;margin:0;border-top:1px solid var(--divider-color)}.device+.device{margin:0}
.device .row{margin:0}.device small{display:block;overflow-wrap:anywhere}.device h3{margin-bottom:4px}
.row input,.row select{min-width:0}.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:20px 0 16px}
.fields label{display:grid;grid-template-columns:minmax(0,1fr);align-content:start;gap:8px;font-size:14px;font-weight:600;min-width:0}
.fields input,.fields select{min-width:0;width:100%;font-size:16px;font-weight:400}
textarea{width:100%;max-width:480px;padding:12px;border-radius:12px;font:inherit;overflow-wrap:anywhere}
:host [hidden]{display:none!important}.count{font-variant-numeric:tabular-nums}
h1,h2,h3,p{margin:0}h1{font-size:23px}h2{font-size:21px;margin:12px 0}h3{font-size:16px}
p,small{line-height:1.55}small{display:block;opacity:.8;font-size:13px}header small{color:#91e8c4;opacity:1}
section{padding:24px;margin-top:16px;border:1px solid var(--divider-color);border-radius:22px;background:var(--card-background-color)}.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:10px 0}.fill{flex:1;min-width:145px;overflow-wrap:anywhere}
button,select,input{font:inherit;background:var(--secondary-background-color);color:inherit;border:1px solid var(--divider-color);border-radius:12px;padding:12px;max-width:100%}button{cursor:pointer;font-weight:600;min-height:42px}
button.primary{background:#006959;color:white;border:1px solid #058776}button:disabled{opacity:.52;cursor:default}
button.danger,#feedback{color:var(--error-color);color:color-mix(in srgb,var(--error-color) 76%,var(--primary-text-color))}:focus-visible{outline:3px solid #1fc6aa;outline-offset:3px}
input[type=checkbox]{width:20px;height:20px;accent-color:#006959;flex-shrink:0}label{cursor:pointer;display:flex;gap:6px;align-items:center;overflow-wrap:anywhere}
.stack{display:grid;gap:8px}.item{border-top:1px solid var(--divider-color);padding:10px 0}.permissions{padding-left:22px;gap:14px}.permissions label{font-size:14px}
.center{text-align:center}.pair{max-width:280px;width:100%;border-radius:16px}.number{font-size:38px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:5px;margin:18px 0}
#feedback:not(:empty){margin:14px 0}.note{border-left:3px solid #17bf9a;padding-left:12px;margin:16px 0}summary{cursor:pointer;padding:12px 0}
@media(max-width:605px){main{padding:12px 12px 52px}header{padding:18px 16px;gap:10px}header:after{width:28px;height:28px}section{padding:16px}button.primary{width:100%}.permissions{padding-left:10px}.device>.fill{flex-basis:100%}.fields{grid-template-columns:minmax(0,1fr)}.row input.fill{min-width:100%}.row select{width:100%}.device .row button{flex:1}.device .row{width:100%}.number{font-size:32px}}
`;
function el(tag, text, cls) {
  const x = document.createElement(tag);
  if(text !== undefined) x.textContent = text;
  if(cls) x.className = cls;
  return x;
}
function row(...children){const x=el("div","","row"); x.append(...children);return x}
function check(name,selected,change){
  const c=el("input"); c.type="checkbox"; c.checked=selected; c.onchange=()=>change(c.checked);
  const x=el("label"); x.append(c,document.createTextNode(name));return x;
}
function select(items, label) {
  const x=el("select");x.setAttribute("aria-label",label);
  for(const [id,name] of items) {const opt=el("option",name);opt.value=id;x.append(opt)}
  return x;
}
class FreyPanel extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this.loaded=false;this.generation=0}
  set hass(v){
    this._hass=v;
    if(v && this.isConnected && !this.loaded){this.loaded=true;this.go(()=>this.overview())}
  }
  connectedCallback(){if(this._hass)this.hass=this._hass}
  disconnectedCallback(){this.stop();this.loaded=false;this.accounts=[];this.shadowRoot.replaceChildren()}
  stop(){clearTimeout(this.timer);this.generation++}
  t(de,en){return this._hass.language?.startsWith("de")?de:en}
  api(op,body={}){return this._hass.callWS({type:"freysense/admin",op,...body})}
  async go(fn){
    try{if(this.feedback)this.feedback.textContent="";await fn()}
    catch(error){if(this.feedback)this.feedback.textContent=error?.code==='storage_unavailable'?this.t("Speichern fehlgeschlagen. Prüfe den Speicher von Home Assistant und wiederhole die Änderung vor einem Neustart.","Save failed. Check Home Assistant storage and retry the change before restarting."):this.t("Das hat nicht geklappt. Prüfe Verbindung, Freigaben und Gültigkeit. Versuche es erneut.","Couldn’t complete that step. Check connection, permissions and expiry, then retry.")}
  }
  button(title,fn,cls=""){
    const b=el("button",title,cls);b.onclick=async()=>{b.disabled=true;await this.go(fn);if(b.isConnected)b.disabled=false};return b;
  }
  screen(title){
    this.stop();
    const m=el("main"),h=el("header"),brand=el("div","","fill"),s=el("section");
    const menu=el("ha-menu-button");menu.hass=this._hass;
    brand.append(el("h1","FreySense"),el("small",this.t("Zuhause verschlüsselt · auf deinem Gerät lesbar","Encrypted at home · readable on your device")));
    h.append(menu,brand);
    this.feedback=el("div");this.feedback.id="feedback";this.feedback.setAttribute("role","alert");
    s.append(el("h2",title));m.append(h,this.feedback,s);
    this.shadowRoot.replaceChildren(el("style",style),m);return s;
  }
  async overview(){
    const box=this.screen(this.t("Verbundene Geräte","Connected devices"));
    const generation=this.generation;
    const data=await this.api("overview");if(this.generation!==generation)return;
    this.accounts=data.users;
    if(data.restore_notice)box.append(el("p",this.t("Nach der Wiederherstellung ist eine neue Kopplung nötig. Entkopple FreySense auf dem Mobilgerät und erstelle dann hier einen neuen Zugang.","After a restore, pair again. Unpair FreySense on the device, then create a new connection here."),"note"));
    if(data.backing_up)box.append(el("p",this.t("Sicherung läuft. Einrichten und Ändern ist danach wieder möglich. Entziehen bleibt möglich.","A backup is running. Set up and edit devices after it finishes. You can still revoke devices."),"note"));
    if(!data.devices.length)box.append(el("p",this.t("Wähle die Daten für dein erstes iPhone oder iPad. Du kannst den Zugriff hier jederzeit ändern.","Choose what your first iPhone or iPad can see. You can change access here at any time.")));
    for(const d of data.devices){
      const who=this.accounts.find(u=>u.id===d.user)?.name||this.t("Gesperrt","Blocked");
      const desc=el("div","","fill");desc.append(el("h3",d.title),el("small",who+" · "+d.count+" · "+(d.online?this.t("Verbunden","Online"):d.connected?this.t("Bereit","Ready"):this.t("Getrennt","Offline"))));
      if(d.last)desc.append(el("small",this.t("Zuletzt verbunden ","Last connected ")+new Date(d.last*1000).toLocaleString()));
      const details=row(desc,row(this.button(this.t("Freigaben","Permissions"),()=>this.choose(d)),
        this.button(this.t("Entziehen","Revoke"),async()=>{if(confirm(this.t("Zugriff für dieses Gerät sofort entziehen?","Revoke access for this device now?"))){await this.api("revoke",{device:d.id});await this.overview()}},"danger")));
      if(data.backing_up)details.querySelector("button").disabled=true;
      details.classList.add('device');box.append(details);
    }
    if(data.backing_up)return;
    const add=el("section");
    add.append(el("h2",this.t("Gerät hinzufügen","Add a device")));
    const name=el("input");name.maxLength=60;name.placeholder=this.t("Gerätename, z. B. Mein iPad","Device name, e.g. My iPad");name.className="fill";
    name.setAttribute("aria-label",name.placeholder);
    const list=select(this.accounts.map(u=>[u.id,u.name]),this.t("Benutzer","User"));
    list.value=this._hass.user.id;
    const fields=el("div","","fields"),nameLabel=el("label",this.t("Gerätename","Device name")),userLabel=el("label",this.t("Home-Assistant-Benutzer","Home Assistant user"));
    nameLabel.append(name);userLabel.append(list);fields.append(nameLabel,userLabel);
    if(!list.value){const placeholder=el("option",this.t("Benutzer wählen","Choose a user"));placeholder.value="";list.prepend(placeholder);list.value=""}
    add.append(el("p",this.t("Binde das Gerät an ein aktives Home-Assistant-Konto. Rein lokale Konten sind ausgeschlossen.","Choose an active Home Assistant account. Local-only accounts cannot be used.")),
      fields,this.button(this.t("Daten auswählen","Choose data"),async()=>{
        if(!name.value.trim()){name.focus();return} if(!list.value){list.focus();return}
        await this.choose({user:list.value,title:name.value.trim()})
      },"primary"));
    box.after(add);
  }
  async choose(d){
    const t=this.t.bind(this), title=t("Freigaben für ","Permissions for ")+d.title;
    const s=this.screen(title);s.append(el("p",t("Daten werden geladen …","Loading data…")));
    const items=[];let more=true,offset=0,baseline;
    const generation=this.generation;
    while(more){
      const result=await this.api("choices",{user:d.user,...(d.id?{device:d.id}:{}),offset,...(baseline?{baseline}:{})});
      if(this.generation!==generation)return;
      items.push(...result.items);more=result.more && result.cursor>offset;offset=result.cursor;baseline=result.baseline;
    }
    s.replaceChildren(el("h2",title),el("p",t("Zunächst nur lesen. Erlaube einzelne Aktionen bewusst. Auch ein Licht kann eine Automation auslösen.","Read-only by default. Allow actions individually. Even a light can trigger an automation.")));
    const chosen=new Map(items.filter(i=>i.selected).map(i=>[i.id,new Set(i.allowed)]));
    const query=el("input");query.type="search";query.className="fill";query.placeholder=t("Gerät, Raum oder Wert","Device, room or reading");query.setAttribute("aria-label",query.placeholder);
    const groups=new Map();
    const types={room:t("Raum","Room"),floor:t("Etage","Floor"),labels:t("Label","Label"),groups:t("Gruppe","Group"),device:t("Gerät","Device"),kind:t("Funktion","Function")};
    for(const i of items){
      i.filters=[];
      for(const field in types)for(const value of [i[field]].flat().filter(Boolean)){
        const key=types[field]+" · "+value;groups.set(key,key);i.filters.push(key);
      }
    }
    const filter=select([["",t("Alle Bereiche","All areas")],...Array.from(groups.entries()).sort()],t("Bereich","Area"));
    const list=el("div"),counter=el("p","","note count"),pager=el("div");counter.setAttribute('role','status');let page=0,visible=[];
    const save=this.button(d.id?t("Änderungen sichern","Save changes"):t("Kopplungscode erstellen","Create pairing code"),async()=>{
      const choices=items.filter(i=>chosen.has(i.id)).map(i=>({key:i.id,entity:i.entity,sensitive:i.sensitive,actions:Array.from(chosen.get(i.id))}));
      if(!choices.length)return;
      if(d.id){await this.api("modify",{device:d.id,choices});return this.overview()}
      const result=await this.api("invite",{user:d.user,title:d.title,choices});this.pair(result)
    },"primary");
    const summary=()=>{
      const control=Array.from(chosen.values()).filter(v=>v.size>0).length;
      counter.textContent=chosen.size+t(" sichtbar · "," visible · ")+control+t(" steuerbar"," controllable");
      save.disabled=!chosen.size
    };
    const actionNames={on:t("Ein","On"),off:t("Aus","Off"),brightness:t("Helligkeit","Brightness"),color:t("Farbe","Color"),temperature:t("Temperatur","Temperature"),mode:t("Modus","Mode"),speed:t("Stufe","Speed"),open:t("Öffnen","Open"),close:t("Schließen","Close"),position:"Position",play:t("Wiedergabe","Play"),pause:"Pause",volume:t("Lautstärke","Volume"),start:"Start",stop:"Stop",cancel:t("Abbrechen","Cancel"),dock:t("Zur Station","Dock")};
    const draw=()=>{
      visible=items.filter(i=>(!filter.value||i.filters.includes(filter.value))&&[i.name,i.entity,...i.filters].join(" ").toLowerCase().includes(query.value.toLowerCase()));
      list.replaceChildren();pager.replaceChildren();
      if(!visible.length)list.append(el("p",t("Keine passenden Werte.","No matching data.")));
      for(const i of visible.slice(page*40,(page+1)*40)){
        const x=el("div","","item"),a=chosen.get(i.id);
        x.append(check(i.name,!!a,ok=>{
          if(ok && i.sensitive && !confirm(t("Diesen sensiblen Status auf dem Gerät anzeigen?","Show this sensitive reading on the device?"))){draw();return}
          if(ok)chosen.set(i.id,new Set());else chosen.delete(i.id);draw()
        }),el("small",[i.room,i.entity,i.temporary?t("Erneut freigeben nach Neustart","Reapprove after restart"):null,i.sensitive?t("Sensibel","Sensitive"):null].filter(Boolean).join(" · ")));
        if(a && i.actions.length){
          const buttons=el("div","","row permissions");
          for(const k of i.actions)buttons.append(check(actionNames[k]||k,a.has(k),ok=>{if(ok)a.add(k);else a.delete(k);summary()}));
          x.append(buttons);
          if(i.actions.some(k=>["brightness","color","speed"].includes(k))){
            x.append(el("small", t("Ist das Gerät aus, erfordern Helligkeit, Farbe und Stufe auch die Freigabe „Ein“.","If the device is off, brightness, color and speed also require On permission.")));
          }
          if(i.kind==="switch" && i.category==="outlet"){
            x.append(el("small", t("Prüfe vor der Freigabe, welches Gerät an dieser Steckdose hängt. Gib keine Heizung oder andere hohe Last frei.","Check what is connected to this outlet before granting access. Leave heaters and other high loads disabled.")));
          }
          if(i.actions.includes("position")){
            x.append(el("small",t("Position erlaubt den gesamten Bereich von 0 bis 100 %.","Position allows the full range from 0 to 100%.")));
          }
        }
        list.append(x)
      }
      summary();
      if(visible.length>40){
        const prev=this.button("←",()=>{page--;draw()}),next=this.button("→",()=>{page++;draw()});
        prev.disabled=!page;next.disabled=(page+1)*40>=visible.length;
        pager.append(row(prev,el("span",(page+1)+" / "+Math.ceil(visible.length/40)),next))
      }
    };
    query.oninput=filter.onchange=()=>{page=0;draw()};
    s.append(row(query,filter),row(this.button(t("Auswahl übernehmen","Select matching"),()=>{
      for(const i of visible)if(!i.sensitive&&!chosen.has(i.id))chosen.set(i.id,new Set());draw()
    }),this.button(t("Auswahl aufheben","Clear matching"),()=>{for(const i of visible)chosen.delete(i.id);draw()})),
    el("small",t("Die Auswahl gilt für alle Treffer. Sensible Werte musst du einzeln hinzufügen. Neue Geräte bleiben privat.","Applies to all matches. Add sensitive readings individually. New devices remain private.")),counter,row(save,this.button(t("Zurück","Back"),()=>this.overview())),list,pager);draw()
  }
  pair(inv){
    const t=this.t.bind(this),s=this.screen(t("Gerät koppeln","Pair device")),id=this.generation;
    s.className="center";
    const hint=el("p",t("Scanne den Code in FreySense oder kopiere ihn auf demselben Gerät.","Scan in FreySense or copy this code on the same device."));
    const image=el("img","","pair");image.alt=t("Einmaliger Kopplungscode","One-time pairing code");
    if(inv.qr.startsWith("data:image/svg+xml"))image.src=inv.qr;
    const status=el("p"),clock=el("small"),digits=el("div","","number");
    status.setAttribute('role','status');
    const copy=this.button(t("Code kopieren","Copy code"),async()=>{
      if(!inv.code || Date.now()>=inv.until*1000)return;
      if(navigator.clipboard && window.isSecureContext){
        try{await navigator.clipboard.writeText(inv.code);copy.textContent=t("Kopiert","Copied");return}catch{}
      }
      const field=el("textarea");field.readOnly=true;field.value=inv.code;field.rows=5;
      field.setAttribute("aria-label",t("Einmalcode auswählen","Select one-time code"));copy.replaceWith(field);field.focus();field.select()
    });
    let matched="";
    const approve=this.button(t("Zahlen stimmen überein · Freigeben","Numbers match · Approve"),async()=>{
      this.stop();
      const result=await this.api("approve",{device:inv.id,compare:matched});
      await this.overview();
      if(result?.delivered===false && this.feedback) {
        this.feedback.textContent=t("Freigegeben. Die letzte Bestätigung fehlt. Versuche auf dem Mobilgerät zuerst, die Kopplung fortzusetzen. Falls das fehlschlägt, entziehe den Zugang hier vor einem neuen Versuch.","Access granted. The final confirmation did not arrive. Try resuming on your mobile device first. If that fails, revoke this access here before pairing again.");
      }
    },"primary");
    approve.hidden=true;
    const cancel=this.button(t("Abbrechen","Cancel"),async()=>{this.stop();try{await this.api("cancel",{device:inv.id})}finally{await this.overview()}});
    s.append(hint,image,el("br"),copy,digits,status,clock,row(approve,cancel));
    const tick=async()=>{
      if(this.generation!==id)return;
      try{
        const state=await this.api("poll",{device:inv.id});
        if(this.generation!==id)return;
        const left=Math.max(0,inv.until-Math.floor(Date.now()/1000));
        clock.textContent=left+t(" Sekunden gültig"," seconds left");
        if(left===0)throw Error();
        if(state.compare){
          image.remove();image.removeAttribute('src');inv.qr='';copy.remove();s.querySelector("textarea")?.remove();inv.code="";matched=state.compare;
          digits.textContent=matched;hint.textContent=t("Vergleiche alle sechs Ziffern auf beiden Geräten.","Match all six digits on both devices.");
          status.textContent=state.confirmed?t("Bestätige nur, wenn beide Anzeigen übereinstimmen.","Approve only if both numbers match."):t("Bestätige zuerst auf dem Mobilgerät.","Confirm on your phone or tablet first.");
          approve.hidden=!state.confirmed
        }else status.textContent=state.online?t("Warte auf dein Gerät …","Waiting for your device…"):t("Verbinde mit dem Relay …","Connecting to relay…");
        this.timer=setTimeout(tick,1000)
      }catch{
        inv.code='';inv.qr='';image.removeAttribute('src');
        if(this.generation===id)s.replaceChildren(el("h2",t("Kopplung abgelaufen oder getrennt","Pairing expired or disconnected")),this.button(t("Erneut versuchen","Try again"),()=>this.overview()))
      }
    };
    tick()
  }
}
if(!customElements.get("freysense-panel"))customElements.define("freysense-panel",FreyPanel);
