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
.item{border-top:1px solid var(--divider-color);padding:10px 0;scroll-margin-block:16px 140px}
.line,.tools,.commit,.intro{display:flex;align-items:center;gap:14px}
.intro{justify-content:space-between;margin-bottom:12px}.intro h2{margin:0}
.tools{flex-wrap:wrap;margin:12px 0;gap:8px}
.tools select{min-width:0;flex:1 1 124px;font-size:16px}
.account{margin-bottom:10px}.account summary{width:fit-content;font-weight:600;cursor:pointer}
.option-button{background:none;border:none;color:var(--primary-text-color);font-size:14px;padding:4px 0;min-height:44px;text-decoration:underline;text-underline-offset:4px}
.account .fields{margin:12px 0 10px}.bulk button{font-size:14px;padding:9px}
.line{justify-content:space-between;min-height:48px}
.identity{display:block;flex:1;min-width:0;overflow-wrap:anywhere}
.identity strong{font-size:16px;font-weight:600}.identity small,.mode small{font-weight:400}
.identity label{display:block;min-height:24px;padding-top:2px}.identity button{padding:0 2px 0 0;background:none;color:inherit;border:none;font-size:14px;min-height:32px;text-align:left;font-weight:400}
.identity button.disclose{display:flex;width:100%;min-height:54px;align-items:center;gap:12px;overflow-wrap:anywhere}
.disclose .copy{display:grid;flex:1;min-width:0;gap:2px}
.disclose::after{content:"";width:9px;height:9px;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(-45deg);margin-right:5px}
.disclose[aria-expanded=true]::after{transform:rotate(45deg)}
.line:has(.disclose){gap:0}.disclose:active{opacity:.68}
.preset{justify-content:space-between;font-size:14px;min-height:48px;gap:10px;padding-left:12px;border-left:2px solid #148c79;margin-block:6px}
.preset span{flex:1}.included{overflow-wrap:anywhere;padding-block:10px;font-size:15px}
.included+.included{border-top:1px solid var(--divider-color)}
.identity .mode{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.mode select{font-size:14px;padding:0 3px 0 0;min-height:34px;background:transparent;border:none;color:inherit;font-weight:500;cursor:pointer;text-overflow:ellipsis}
.toggle{display:flex;align-items:center;justify-content:center;min-height:48px;min-width:48px;flex-shrink:0}
.toggle input{appearance:none;display:block;width:46px;height:28px;min-height:28px;padding:2px;margin:0;border:1px solid transparent;border-radius:20px;cursor:pointer;background:#697880}
.toggle input::before{content:"";display:block;width:22px;height:22px;background:white;border-radius:50%;box-shadow:0 1px 3px #0002}
.toggle input:checked{background:#007765}.toggle input:checked::before{transform:translateX(18px)}
.search{display:flex;align-items:center;width:100%;margin:16px 0;border-radius:14px;background:var(--secondary-background-color)}
.search span{margin-left:16px;flex-shrink:0;display:block;border:2px solid currentColor;width:14px;height:14px;border-radius:50%;opacity:.65;position:relative}
.search span:after{content:"";position:absolute;top:11px;left:8px;transform:rotate(45deg);width:7px;height:2px;border-radius:1px;background:currentColor}
.search input{flex:1;min-width:0;background:transparent;border:none;font-size:16px;padding-left:9px}
.search input::placeholder{color:inherit;opacity:.72}
.children,.permissions{padding:6px 12px;border-radius:14px;background:var(--secondary-background-color);margin:7px 0}
.children h3{margin:12px 0 6px;font-size:14px}.children h3+.item{border-top:none}
.children .item{padding:7px 0}.children strong{font-size:15px;font-weight:500}
.permissions label{font-size:14px;min-height:40px}.permissions .row{margin:0}
.count{font-size:14px;font-weight:600;line-height:1.45;min-width:0}
.intro+p{font-size:15px;line-height:1.4}.commit{flex-wrap:wrap}
.commit{position:sticky;bottom:0;padding:14px 0 max(14px,env(safe-area-inset-bottom));border-top:1px solid var(--divider-color);background:var(--card-background-color);z-index:1}
.commit .count{flex:1}.commit button{min-height:46px}.notice{margin:10px 0 16px}
@media(max-height:500px){.commit{position:static}}
@media(forced-colors:active){.toggle input{appearance:auto}.toggle input::before{display:none}}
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
// A tab can be discarded while the user is in the app. Retain only the
// opaque invitation reference, never a QR, one-time code or comparison.
const reference="freysense.pending";
function pending(){
  try{
    const ref=JSON.parse(sessionStorage.getItem(reference));
    if(ref&&/^[A-Za-z0-9_-]{22}$/.test(ref.id)&&Number.isSafeInteger(ref.until)
      &&ref.until*1000>Date.now())return {id:ref.id,until:ref.until};
    sessionStorage.removeItem(reference);
  }catch{}
}
class FreyPanel extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this.loaded=false;this.generation=0}
  set hass(v){
    this._hass=v;
    if(v && this.isConnected && !this.loaded){
      this.loaded=true;
      const ref=pending();
      this.go(()=>ref?this.pair(ref):this.overview());
    }
  }
  connectedCallback(){if(this._hass)this.hass=this._hass}
  disconnectedCallback(){this.stop();this.loaded=false;this.accounts=[];this.shadowRoot.replaceChildren()}
  stop(){
    clearTimeout(this.timer);
    this.cleanup?.();this.cleanup=null;
    this.generation++;
  }
  t(de,en){return this._hass.language?.startsWith("de")?de:en}
  api(op,body={}){return this._hass.callWS({type:"freysense/admin",op,...body})}
  async go(fn){
    try{if(this.feedback)this.feedback.textContent="";await fn()}
    catch(error){if(this.feedback)this.feedback.textContent=error?.code==='storage_unavailable'?this.t("Speichern fehlgeschlagen. Prüfe den Speicher von Home Assistant und wiederhole die Änderung vor einem Neustart.","Save failed. Check Home Assistant storage and retry the change before restarting."):this.t("Das hat nicht geklappt. Prüfe Verbindung, Freigaben und Gültigkeit. Versuche es erneut.","Couldn’t complete that step. Check connection, permissions and expiry, then retry.")}
  }
  button(title,fn,cls=""){
    const b=el("button",title,cls);
    b.onclick=async()=>{
      if(b.getAttribute("aria-busy")==="true")return;
      b.setAttribute("aria-busy","true");
      try{await this.go(fn)}finally{b.removeAttribute("aria-busy")}
    };
    return b;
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
    this.hasDevices=data.devices.length>0;
    const t=this.t.bind(this);
    const start=()=>{
      const titles=new Set(data.devices.map(d=>d.title));
      let n=1;
      while(titles.has("iPhone / iPad "+n))n++;
      const user=this.accounts.find(u=>u.id===this._hass.user.id);
      return this.choose({user:user?.id,title:"iPhone / iPad "+n});
    };
    for(const d of data.devices){
      const who=this.accounts.find(u=>u.id===d.user)?.name||t("Gesperrt","Blocked");
      const desc=el("div","","fill");
      desc.append(el("h3",d.title),el("small",who+" · "+d.count+t(" sichtbar"," visible")+" · "+d.controls+t(" steuerbar"," controllable")));
      const status=d.online?t("Verbunden","Online"):d.connected?t("Bereit","Ready"):t("Getrennt","Offline");
      desc.append(el("small",status+(d.last?" · "+new Date(d.last*1000).toLocaleString():"")));
      const edit=this.button(t("Freigaben","Permissions"),()=>this.choose(d));
      edit.disabled=data.backing_up||!this.accounts.some(u=>u.id===d.user);
      const revoke=this.button(t("Entziehen","Revoke"),async()=>{
        if(confirm(t("Zugriff für dieses Gerät sofort entziehen?","Revoke access for this device now?"))){
          await this.api("revoke",{device:d.id});await this.overview()
        }
      },"danger");
      const details=row(desc,row(edit,revoke));details.classList.add("device");box.append(details);
    }
    if(data.backing_up)return;
    if(!this.accounts.length){
      box.append(el("p",t("Für die Verbindung brauchst du einen aktiven Benutzer, der auch außerhalb des Heimnetzes zugreifen darf.","You need an active Home Assistant user with remote access to connect.")));
      return;
    }
    if(!data.devices.length&&!data.restore_notice)return start();
    box.append(this.button(t("iPhone oder iPad verbinden","Connect iPhone or iPad"),start,"primary"));
  }
  async choose(d){
    const t=this.t.bind(this);
    const s=this.screen(d.id?t("Freigaben für ","Permissions for ")+d.title:t("Geräte auswählen","Choose devices"));
    const generation=this.generation;
    const chosen=new Map();
    let readOnly=d.read_only===true;
    const account=el("div","","account"),fields=el("div","","fields");
    const name=el("input");
    if(!d.id){
      const owner=this.accounts.find(u=>u.id===d.user);
      const list=select(this.accounts.map(u=>[u.id,u.name]),t("Benutzer","User"));
      if(!owner){
        const placeholder=el("option",t("Benutzer wählen","Choose a user"));
        placeholder.value="";placeholder.disabled=true;list.prepend(placeholder);
      }
      list.value=owner?.id||"";
      list.onchange=()=>this.go(async()=>{
        if(chosen.size&&!confirm(t("Beim Wechsel des Benutzers wird die Auswahl zurückgesetzt. Weiter?","Changing users clears this selection. Continue?"))){
          list.value=d.user;return
        }
        await this.choose({...d,user:list.value,custom:name.value});
      });
      name.maxLength=60;name.placeholder=d.title;name.value=d.custom||"";
      const userLabel=el("label",t("Home-Assistant-Benutzer","Home Assistant user")),nameLabel=el("label",t("Gerätename (optional)","Device name (optional)"));
      userLabel.append(list);nameLabel.append(name);fields.append(userLabel,nameLabel);
      account.append(fields,el("small",t("Die Rechte dieses Benutzers gelten auch in FreySense. Der Name hilft dir später, die Verbindung zu erkennen.","This user’s permissions apply in FreySense. The device name helps you recognize this connection later.")));
      if(!owner){
        s.append(account,el("p",t("Dein Konto ist auf lokalen Zugriff beschränkt. Wähle einen Benutzer mit Fernzugriff.","Your account is limited to local access. Choose a user with remote access.")));
        return;
      }
    }
    const loading=el("p",t("Geräte werden geladen …","Loading devices…"));s.append(loading);
    const items=[];let more=true,offset=0,baseline;
    try{
      while(more){
        const result=await this.api("choices",{user:d.user,...(d.id?{device:d.id}:{}),offset,...(baseline?{baseline}:{})});
        if(this.generation!==generation)return;
        if(result.more&&result.cursor<=offset)throw Error();
        items.push(...result.items);more=result.more;offset=result.cursor;baseline=result.baseline;
      }
    }catch(error){
      if(this.generation!==generation)return;
      loading.replaceWith(this.button(t("Erneut versuchen","Try again"),()=>this.choose(d)));throw error
    }
    loading.remove();
    for(const i of items)if(i.selected)chosen.set(i.id,new Set(i.allowed));
    // Keep switchable devices easy to find even in a home with hundreds of sensors.
    const collator=new Intl.Collator(this._hass.language,{numeric:true,sensitivity:"base"});
    items.sort((a,b)=>Number(!!b.actions.length)-Number(!!a.actions.length)||collator.compare(a.name,b.name));
    const query=el("input");query.type="search";query.placeholder=t("Geräte suchen","Search devices");query.setAttribute("aria-label",query.placeholder);
    const groups=new Map();
    const types={room:t("Raum","Room"),floor:t("Etage","Floor"),labels:t("Label","Label"),groups:t("Gruppe","Group"),device:t("Gerät","Device"),kind:t("Funktion","Function")};
    for(const i of items){
      i.filters=[];
      for(const field in types)for(const value of [i[field]].flat().filter(Boolean)){
        const key=types[field]+" · "+value;groups.set(key,key);i.filters.push(key);
      }
      i.terms=[i.name,i.entity,...i.filters].join(" ").toLowerCase();
    }
    const filter=select([["",t("Alle Bereiche","All areas")],...Array.from(groups.entries()).sort()],t("Bereich","Area"));
    const count=items.filter(i=>i.actions.length).length;
    const scope=select([["",t("Alle","All")+" ("+items.length+")"],["control",t("Steuerbar","Controllable")+" ("+count+")"],["chosen",t("Ausgewählt","Selected")]],t("Ansicht","View"));
    const list=el("div"),counter=el("p","","count"),pager=el("div"),commit=el("div","","commit");
    counter.setAttribute("role","status");let page=0,visible=[],busy=false;
    const save=this.button(d.id?t("Änderungen sichern","Save changes"):t("Kopplungscode erstellen","Create pairing code"),async()=>{
      if(busy||(!d.id&&!chosen.size))return;
      const choices=items.filter(i=>chosen.has(i.id)).map(i=>({key:i.id,entity:i.entity,sensitive:i.sensitive,actions:Array.from(chosen.get(i.id)),...(fixed(i)?{simple:true}:{})}));
      busy=true;s.inert=true;
      try{
        if(d.id){
          await this.api("modify",{device:d.id,choices,read_only:readOnly});
          if(this.generation===generation)await this.overview();
        }else{
          const result=await this.api("invite",{user:d.user,title:name.value.trim()||d.title,choices,read_only:readOnly});
          if(this.generation===generation)this.pair(result)
        }
      }finally{busy=false;s.inert=false}
    },"primary");
    const actions={
      vehicle_on:t("Einschalten","Turn on"),
      vehicle_off:t("Ausschalten","Turn off"),
      access_lock:t("Verriegeln","Lock"),access_unlock:t("Entriegeln","Unlock"),access_unlatch:t("Tür öffnen","Open door"),
      access_press:t("Auslösen","Press"),access_open:t("Öffnen","Open"),access_close:t("Schließen","Close"),access_stop:"Stop",access_position:"Position",
      vehicle_lock:t("Verriegeln","Lock"),
      vehicle_unlock:t("Entriegeln","Unlock"),
      vehicle_level:t("Stufe","Level"),
      vehicle_temperature:t("Solltemperatur","Target temperature"),
      vehicle_limit:t("Ladelimit","Charge limit"),
      vehicle_refresh_data:t("Daten aktualisieren","Refresh data"),
      vehicle_unlock_charger:t("Ladestecker entriegeln","Unlock charge plug"),
      vehicle_open_trunk:t("Kofferraum öffnen","Open trunk"),
      vehicle_close_trunk:t("Kofferraum schließen","Close trunk"),
      vehicle_find_vehicle:t("Fahrzeug orten","Locate vehicle"),
      vehicle_open_sunshade:t("Sonnenblende öffnen","Open sunshade"),
      vehicle_close_sunshade:t("Sonnenblende schließen","Close sunshade"),
      vehicle_open_windows:t("Fenster öffnen","Open windows"),
      vehicle_close_windows:t("Fenster schließen","Close windows"),
      vehicle_quick_cool:t("Schnell kühlen","Quick cool"),
      vehicle_quick_heat:t("Schnell heizen","Quick heat"),
      vehicle_windshield_defrost:t("Frontscheibe enteisen","Defrost windshield"),
      play_sound:t("Ton abspielen","Play sound"),on:t("Ein","On"),off:t("Aus","Off"),brightness:t("Helligkeit","Brightness"),color:t("Farbe","Color"),temperature:t("Temperatur","Temperature"),mode:t("Modus","Mode"),speed:t("Stufe","Speed"),open:t("Öffnen","Open"),close:t("Schließen","Close"),position:"Position",play:t("Wiedergabe","Play"),pause:"Pause",volume:t("Lautstärke","Volume"),start:"Start",stop:"Stop",cancel:t("Abbrechen","Cancel"),dock:t("Zur Station","Dock")};
    // Group only on HA registry identity. Similar names never imply shared permissions.
    // Broad search selection skips outlets and protected readings. Explicit
    // device selection includes its visible functions, with per-item overrides.
    const individual=i=>i.sensitive||(i.kind==="switch"&&i.category==="outlet");
    const deviceId=i=>i.deviceKey?"device/"+i.deviceKey:"item/"+i.id;
    const devices=new Map(),presets=new Set();
    for(const i of items){
      const id=deviceId(i);
      if(!devices.has(id))devices.set(id,[]);
      devices.get(id).push(i);
    }
    const included=i=>!!i.deviceKey&&!!i.vehicleFeature&&!individual(i);
    // A hand-picked list that happens to match the preset stays manual.
    for(const [id,all] of devices){
      const active=all.filter(i=>chosen.has(i.id));
      if(active.length&&active.every(i=>i.simple&&included(i)))presets.add(id);
    }
    const fixed=i=>presets.has(deviceId(i));
    const search=el("label","","search");
    const glass=el("span");glass.setAttribute("aria-hidden","true");search.append(glass,query);
    const tools=el("div","","tools");tools.append(filter,scope);
    const selectAll=this.button(t("Alle Treffer übernehmen","Select matches"),()=>{
      for(const i of visible)if(!fixed(i)&&!individual(i)&&!chosen.has(i.id))chosen.set(i.id,new Set(readOnly?[]:i.actions));
      draw();closeOptions();
    });
    const clear=this.button(t("Treffer abwählen","Deselect matches"),()=>{
      for(const i of visible)if(!fixed(i))chosen.delete(i.id);
      draw();closeOptions();
    });
    const info=el("small",t("Steckdosen und einzeln geschützte Werte bleiben bei der Sammelauswahl aus.","Selecting matches skips outlets and individually protected readings."));
    const bulk=row(selectAll,clear);bulk.classList.add("bulk");
    const connection=select([["control",t("Lesen & steuern","Read & control")],["read",t("Nur lesen","Read only")]],t("Zugriff für die Verbindung","Connection access"));
    connection.value=readOnly?"read":"control";
    if(count)account.append(row(el("strong",t("Ganze Verbindung","Entire connection")),connection));
    account.append(tools,bulk,info);
    const intro=el("div","","intro"),heading=s.querySelector("h2");
    const options=this.button(t("Optionen","Options"),()=>{
      account.hidden=!account.hidden;
      options.setAttribute("aria-expanded",String(!account.hidden));
    },"option-button");
    const closeOptions=()=>{account.hidden=true;options.setAttribute("aria-expanded","false")};
    // Keep filters and optional account fields off the normal pairing path.
    account.id="sync-options";
    options.setAttribute("aria-controls",account.id);closeOptions();
    intro.append(heading,options);
    const activeFilter=this.button("",()=>{filter.value="";scope.value="";page=0;draw()},"option-button");
    const summary=()=>{
      const selected=new Set(),controlled=new Set();
      for(const i of items){
        const grant=chosen.get(i.id);
        if(!grant)continue;
        selected.add(deviceId(i));
        if(grant.size)controlled.add(deviceId(i));
      }
      counter.textContent=selected.size+t(" ausgewählt"," selected")+(controlled.size?" · "+controlled.size+t(" steuerbar"," controllable"):"");
      save.disabled=(!chosen.size&&!d.id)||busy;
      selectAll.disabled=!visible.some(i=>!fixed(i)&&!individual(i)&&!chosen.has(i.id));
      clear.disabled=!visible.some(i=>!fixed(i)&&chosen.has(i.id));
    };
    let serial=0;
    const entry=(members,notify,child=false)=>{
      const first=members[0],id=deviceId(first),device=devices.get(id),total=device.length;
      const hasPreset=!child&&device.some(included);
      const group=!child&&(total>1||hasPreset);
      const filtered=group&&members.length<total;
      const shortName=child&&first.device&&first.name.startsWith(first.device+" ")
        ?first.name.slice(first.device.length+1).trim():first.name;
      const title=group?(first.device||first.name):(shortName||first.name);
      const rooms=[...new Set(members.map(i=>i.room).filter(Boolean))].join(" · ");
      const x=el("div","","item"),line=el("div","","line"),identity=el("div","","identity");
      const switchLabel=el("label","","toggle"),sync=el("input");
      sync.type="checkbox";sync.setAttribute("role","switch");sync.id="sync-"+(++serial);
      sync.setAttribute("aria-label",title);
      switchLabel.htmlFor=sync.id;switchLabel.append(sync);
      line.append(identity,switchLabel);x.append(line);
      const meta=el("small"),access=el("div","","mode"),inside=el("div","","children");
      inside.hidden=true;
      const reveal=this.button("",()=>{
        inside.hidden=!inside.hidden;
        if(!inside.hidden)renderMembers();
        reveal.setAttribute("aria-expanded",String(!inside.hidden));
        refresh();
      });
      reveal.setAttribute("aria-expanded","false");
      const preset=el("input"),option=el("label","","preset toggle");
      if(group){
        inside.id="details-"+serial;
        reveal.classList.add("disclose");reveal.setAttribute("aria-controls",inside.id);
        const copy=el("span","","copy");copy.append(el("strong",title),meta);
        reveal.append(copy);identity.append(reveal);
        if(hasPreset){
          const text=el("span","Simple Stats (Recommended)");
          preset.type="checkbox";preset.setAttribute("role","switch");
          preset.setAttribute("aria-label","Simple Stats (Recommended) · "+title);
          const hint=el("small",t("Neue passende Funktionen automatisch hinzufügen","Automatically include new matching functions"));
          const copy=el("span");copy.append(text,hint);
          option.append(copy,preset);x.append(option);
          preset.onchange=()=>{
            if(preset.checked){
              // This switch represents the entire device, never just search hits.
              presets.add(id);
              for(const i of device){
                if(included(i))chosen.set(i.id,new Set(readOnly?[]:i.actions));
                else chosen.delete(i.id);
              }
            }else presets.delete(id); // keep this selection as a starting point for customization
            update();
          };
        }
        x.append(inside);
      }else{
        const caption=el("label");caption.htmlFor=sync.id;caption.append(el("strong",title));
        identity.append(caption,meta);
      }
      identity.append(access);
      const mode=select([
        ["control",t("Lesen & steuern","Read & control")],
        ["read",t("Nur lesen","Read only")],
        ["custom",t("Anpassen …","Customize…")]
      ],t("Zugriff für ","Access for ")+title);
      const readonly=el("small",t("Nur lesen","Read only"));
      const edit=this.button(t("Aktionen","Actions"),()=>{fine.hidden=!fine.hidden;refresh()},"option-button");
      access.append(mode,readonly,edit);
      const fine=el("div","","permissions"),checks=new Map();
      fine.hidden=true;
      if(!group&&first.actions.length){
        const buttons=row();
        for(const k of first.actions){
          const action=check(actions[k]||k,false,yes=>{
            const grant=chosen.get(first.id);if(!grant||readOnly)return;
            if(yes)grant.add(k);else grant.delete(k);
            refresh();notify();
          });
          checks.set(k,action.firstChild);buttons.append(action);
        }
        fine.append(buttons);
        if(first.actions.some(k=>["brightness","color","speed"].includes(k))){
          fine.append(el("small",t("Zum Einschalten über Helligkeit, Farbe oder Stufe ist auch „Ein“ nötig.","To wake a device with brightness, color or speed, allow On too.")));
        }
        x.append(fine);
      }
      if(!group&&first.category==="outlet"&&first.actions.length)
        x.append(el("small",t("Nur freigeben, wenn die angeschlossene Last für Fernsteuerung geeignet ist.","Only share if the connected load is safe for remote control.")));
      const renderMembers=()=>{
        const sections=[
          [t("Steuerung","Controls"),[]],
          [t("Sensoren","Sensors"),[]],
          [t("Diagnose","Diagnostics"),[]]
        ];
        const locked=fixed(first);
        const shown=locked?device.filter(i=>chosen.has(i.id)):members;
        for(const i of shown)sections[i.diagnostic?2:i.actions.length?0:1][1].push(i);
        inside.replaceChildren();
        for(const [label,values] of sections){
          if(!values.length)continue;
          inside.append(el("h3",label));
          for(const i of values){
            if(locked){
              const name=i.device&&i.name.startsWith(i.device+" ")?i.name.slice(i.device.length+1):i.name;
              inside.append(el("div",name,"included"));
            }else inside.append(entry([i],()=>{refresh();notify()},true));
          }
        }
      };
      const refresh=()=>{
        const locked=fixed(first);
        const active=(locked?device:members).filter(i=>chosen.has(i.id)),capable=active.filter(i=>i.actions.length);
        const granted=capable.filter(i=>chosen.get(i.id).size);
        const all=capable.every(i=>chosen.get(i.id).size===i.actions.length);
        sync.checked=active.length>0;
        if(group){
          preset.checked=locked;
          option.hidden=filtered&&!locked;
          const count=locked?active.length:active.length?active.length+"/"+members.length:String(members.length);
          const suffix=filtered&&!locked?t(" Treffer"," matches"):t(" Funktionen"," functions");
          meta.textContent=[rooms,count+suffix,locked?(granted.length?t("Lesen & steuern","Read & control"):t("Nur lesen","Read only")):""].filter(Boolean).join(" · ");
        }else{
          meta.textContent=[child?"":rooms||first.device,first.temporary?t("Bis zum Neustart","Until restart"):""].filter(Boolean).join(" · ");
          meta.hidden=!meta.textContent;
        }
        access.hidden=locked||!active.length||(child&&!first.actions.length);
        mode.hidden=readOnly||!capable.length;readonly.hidden=!mode.hidden;
        mode.value=!granted.length?"read":all?"control":"custom";
        mode.options[2].textContent=mode.value==="custom"?t("Individuell","Custom"):t("Anpassen …","Customize…");
        edit.hidden=group||mode.value!=="custom"||!fine.hidden;
        if(!active.length)fine.hidden=true;
        for(const [k,c] of checks)c.checked=!!chosen.get(first.id)?.has(k);
      };
      const update=()=>{
        if(!inside.hidden)renderMembers();
        refresh();notify();
      };
      sync.onchange=()=>{
        if(fixed(first)){
          presets.delete(id);
          for(const i of device)chosen.delete(i.id);
          update();return;
        }
        for(const i of members){
          if(sync.checked)chosen.set(i.id,new Set(readOnly?[]:i.actions));else chosen.delete(i.id);
        }
        update();
      };
      mode.onchange=()=>{
        if(readOnly||fixed(first))return;
        if(mode.value==="custom"){
          if(group){
            inside.hidden=false;renderMembers();reveal.setAttribute("aria-expanded","true");
          }else fine.hidden=false;
          refresh();return;
        }
        // Mode changes never enable unselected readings, even on a partial device.
        for(const i of members)if(chosen.has(i.id))chosen.set(i.id,new Set(mode.value==="control"?i.actions:[]));
        fine.hidden=true;update();
      };
      if(filtered&&query.value.trim()&&!fixed(first)){
        inside.hidden=false;reveal.setAttribute("aria-expanded","true");renderMembers();
      }
      refresh();return x;
    };
    const draw=()=>{
      const term=query.value.trim().toLowerCase();
      visible=items.filter(i=>(!filter.value||i.filters.includes(filter.value))&&(!scope.value||(scope.value==="chosen"?chosen.has(i.id):i.actions.length))&&i.terms.includes(term));
      const rows=new Map();
      for(const i of visible){
        const key=deviceId(i);
        if(!rows.has(key))rows.set(key,[]);
        rows.get(key).push(i);
      }
      const filters=[filter,scope].filter(c=>c.value).map(c=>c.selectedOptions[0].textContent);
      activeFilter.hidden=!filters.length;activeFilter.textContent=filters.join(" · ")+" ×";
      list.replaceChildren();pager.replaceChildren();
      page=Math.max(0,Math.min(page,Math.ceil(rows.size/40)-1));
      if(!rows.size)list.append(el("p",t("Keine passenden Geräte.","No matching devices.")));
      const update=()=>{
        // Keep the open picker and focus when only the permissions changed.
        if(scope.value==="chosen"&&visible.some(i=>!chosen.has(i.id)))draw();else summary();
      };
      for(const members of [...rows.values()].slice(page*40,(page+1)*40))list.append(entry(members,update));
      if(rows.size>40){
        const move=delta=>{page+=delta;draw();search.scrollIntoView({block:"start"})};
        const prev=this.button("←",()=>move(-1)),next=this.button("→",()=>move(1));
        prev.setAttribute("aria-label",t("Vorherige Seite","Previous page"));next.setAttribute("aria-label",t("Nächste Seite","Next page"));
        prev.disabled=!page;next.disabled=(page+1)*40>=rows.size;
        pager.append(row(prev,el("span",(page+1)+" / "+Math.ceil(rows.size/40)),next))
      }
      summary();
    };
    query.oninput=filter.onchange=scope.onchange=()=>{page=0;draw()};
    // A home with no supported actions tells us nothing about the account's role.
    s.append(intro);
    const policy=el("small");
    const explain=()=>{policy.textContent=readOnly?t("Diese Verbindung ist auf „Nur lesen“ eingestellt.","This connection is set to read only."):t("Neue Geräte kannst du direkt steuern, wenn sie Aktionen unterstützen.","New devices include controls where available.")};
    if(count){explain();s.append(policy)}
    connection.onchange=()=>{
      readOnly=connection.value==="read";
      for(const i of items)if(chosen.has(i.id))chosen.set(i.id,new Set(readOnly?[]:i.actions));
      explain();draw();
    };
    commit.append(counter);
    if(d.id||this.hasDevices)commit.append(this.button(t("Zurück","Back"),()=>this.overview()));
    commit.append(save);s.append(search,account,activeFilter,list,pager,commit);draw();
  }
  pair(inv){
    const t=this.t.bind(this),s=this.screen(t("Gerät koppeln","Pair device")),id=this.generation;
    s.className="center";
    try{sessionStorage.setItem(reference,JSON.stringify({id:inv.id,until:inv.until}))}catch{}
    const forget=()=>{
      try{if(pending()?.id===inv.id)sessionStorage.removeItem(reference)}catch{}
    };
    const hint=el("p",inv.code
      ?t("Scanne den Code oder kopiere ihn und wechsle zu FreySense.","Scan the code or copy it and switch to FreySense.")
      :t("Füge den kopierten Code in FreySense ein. Falls du ihn nicht mehr hast, brich ab und erstelle einen neuen.","Paste the copied code in FreySense. If you no longer have it, cancel and create a new one."));
    const image=el("img","","pair");image.alt=t("Einmaliger Kopplungscode","One-time pairing code");
    if(inv.qr?.startsWith("data:image/svg+xml"))image.src=inv.qr;
    const status=el("p"),clock=el("small"),digits=el("div","","number");
    status.setAttribute("role","status");
    const expired=()=>Date.now()>=inv.until*1000;
    const copy=this.button(t("Code kopieren","Copy code"),async()=>{
      if(!inv.code||expired())return;
      if(navigator.clipboard&&window.isSecureContext){
        try{await navigator.clipboard.writeText(inv.code);copy.textContent=t("Kopiert","Copied");return}catch{}
      }
      if(!inv.code||expired()||this.generation!==id)return;
      const field=el("textarea");field.readOnly=true;field.value=inv.code;field.rows=5;
      field.setAttribute("aria-label",t("Einmalcode auswählen","Select one-time code"));
      hint.textContent=t("Kopiere den markierten Code und füge ihn in FreySense ein.","Copy the selected code and paste it into FreySense.");
      copy.replaceWith(field);field.focus();field.select();field.setSelectionRange(0,field.value.length);
    });
    const codeBox=el("div");
    if(inv.code)codeBox.append(image,el("br"),copy);
    const clearCode=()=>{inv.code="";inv.qr="";image.removeAttribute("src");codeBox.replaceChildren()};
    let matched="",request=0,submitting=false;
    const finish=async accept=>{
      if(submitting||this.generation!==id||(accept&&(!matched||approve.hidden||expired())))return;
      submitting=true;request++;clearTimeout(this.timer);
      approve.hidden=true;cancel.disabled=true;clearCode();
      const compare=matched;
      digits.textContent="";hint.textContent="";clock.textContent="";
      status.textContent=t("Einen Moment …","One moment…");
      try{
        const result=await this.api(accept?"approve":"cancel",{device:inv.id,...(accept?{compare}:{})});
        forget();
        if(this.generation!==id)return;
        await this.overview();
        if(result?.delivered===false&&this.feedback)
          this.feedback.textContent=t("Freigegeben. Kehre zu FreySense zurück, um die Kopplung abzuschließen.","Access granted. Return to FreySense to finish pairing.");
      }catch(error){
        // A lost reply is ambiguous. Never replay a decision.
        if(this.generation!==id)return;
        if(!accept)forget();
        s.replaceChildren(el("p",t("Die Antwort fehlt. Prüfe den Zugriff in der Übersicht.","No response. Check access in the overview.")),
          this.button(t("Zur Übersicht","Open overview"),()=>{forget();return this.overview()}));
        throw error;
      }
    };
    const approve=this.button(t("Zahlen stimmen überein · Freigeben","Numbers match · Approve"),()=>finish(true),"primary");
    approve.hidden=true;
    const cancel=this.button(t("Abbrechen","Cancel"),()=>finish(false));
    s.append(hint,codeBox,digits,status,clock,row(approve,cancel));
    const resetMatch=()=>{approve.hidden=true;matched="";digits.textContent=""};
    const end=()=>{
      forget();this.stop();
      s.replaceChildren(el("h2",t("Kopplung beendet","Pairing ended")),
        this.button(t("Zur Übersicht","Open overview"),()=>this.overview()));
    };
    const retry=()=>{
      resetMatch();
      status.textContent=t("Verbindung wird wiederhergestellt …","Reconnecting…");
    };
    const tick=async()=>{
      if(this.generation!==id||submitting)return;
      if(expired())return end();
      const serial=++request;
      const current=()=>this.generation===id&&serial===request;
      const left=inv.until-Math.floor(Date.now()/1000);
      clock.textContent=left+t(" Sekunden gültig"," seconds left");
      this.timer=setTimeout(()=>{if(current()){retry();tick()}},Math.min(left*1000,5000));
      try{
        const state=await this.api("poll",{device:inv.id});
        if(!current())return;
        if(expired()||state.until!==inv.until)return end();
        if(state.compare){
          clearCode();matched=state.compare;digits.textContent=matched;
          hint.textContent=t("Vergleiche alle sechs Ziffern mit FreySense.","Compare all six digits with FreySense.");
          status.textContent=state.confirmed?t("Gib den Zugriff nur bei gleichen Zahlen frei. Kehre danach zur App zurück.","Approve only if the numbers match. Then return to the app."):t("Bestätige die Zahlen zuerst in FreySense.","Confirm the numbers in FreySense first.");
          approve.hidden=!state.confirmed;
        }else{
          resetMatch();
          status.textContent=state.online?t("Warte auf dein Gerät …","Waiting for your device…"):t("Verbinde mit dem Relay …","Connecting to relay…");
        }
      }catch(error){
        if(!current())return;
        if(expired()||error?.code==="invalid_request")return end();
        retry();
      }
      clearTimeout(this.timer);this.timer=setTimeout(tick,1000);
    };
    const resume=()=>{
      if(this.generation!==id||submitting)return;
      request++;clearTimeout(this.timer);resetMatch();
      if(!document.hidden)tick();
    };
    document.addEventListener("visibilitychange",resume);
    window.addEventListener("pageshow",resume);
    this.cleanup=()=>{
      document.removeEventListener("visibilitychange",resume);
      window.removeEventListener("pageshow",resume);
      clearCode();resetMatch();
    };
    tick();
  }
}
if(!customElements.get("freysense-panel"))customElements.define("freysense-panel",FreyPanel);
