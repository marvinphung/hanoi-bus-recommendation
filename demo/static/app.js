'use strict';
const $=id=>document.getElementById(id), fmt=n=>Math.round(n).toLocaleString('vi-VN'), f1=n=>Number(n).toFixed(1), f4=n=>Number(n).toFixed(4), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const colors=['#1978b8','#9856b6','#df8440','#24866c'];
let data,places=new Map(),O,D,results=[],selected=0,last=null,pick=null,loading=false,timer,dirty=true,showAll=false;
const weights=['Thời gian','Số lần chuyển tuyến','Khoảng cách đi bộ','Chi phí'];
$('weights').innerHTML=weights.map((n,i)=>`<div class="weight"><label for="w${i}">${n}</label><output id="v${i}"></output><input type="range" id="w${i}" min="0" max="100" value="${[40,20,25,15][i]}" aria-label="${n}"></div>`).join('');
function wValues(){return weights.map((_,i)=>Number($('w'+i).value))}
function updateWeights(){let w=wValues(),s=w.reduce((a,b)=>a+b,0);$('sumW').textContent=s?`${s}% tổng`:'Tổng bằng 0';w.forEach((n,i)=>$('v'+i).textContent=s?`${Math.round(n/s*100)}%`:'0%');document.querySelectorAll('.presets button').forEach(b=>b.classList.toggle('chosen',b.dataset.w===w.join(',')))}
function weightChanged(){updateWeights();markFlowStale();clearTimeout(timer);if(!dirty&&last&&!loading&&wValues().some(Boolean))timer=setTimeout(()=>search(true),240)}
for(let i=0;i<4;i++)$('w'+i).addEventListener('input',weightChanged);
document.querySelectorAll('.presets button').forEach(b=>b.onclick=()=>{b.dataset.w.split(',').forEach((n,i)=>$('w'+i).value=n);weightChanged()});updateWeights();
function change(){dirty=true;showAll=false;markFlowStale();clearTimeout(timer);if(results.length||last){results=[];last=null;selected=0;$('resultList').innerHTML='<div class="empty">Đã thay đổi điều kiện. Bấm tìm lộ trình để cập nhật.</div>';$('journey').innerHTML='<div class="empty">Chờ kết quả mới.</div>';$('compare').innerHTML='<p class="empty">Chờ kết quả mới.</p>';$('calcBody').innerHTML='';$('export').disabled=true;}$('resultCount').textContent='Chưa có kết quả';$('paretoMode').textContent='';$('mapRecommendation').innerHTML='<span>Chọn điểm đi và đến, sau đó tìm lộ trình.</span>';scheduleDraw()}
function setPoint(which,p,custom=false){if(!p)return;hidePlaceMatches();let id=which==='o'?'origin':'destination',s=$(id),key=p.ma;if(custom){key='CUSTOM_'+which;let old=s.querySelector(`[value="${key}"]`);if(old)old.remove();let opt=document.createElement('option');opt.value=key;opt.textContent=p.ten;s.append(opt);p={...p,ma:key};places.set(key,p)}if(which==='o')O=p;else D=p;s.value=key;$(id+'Query').value=p.ten;$(id+'Coord').textContent=`${p.vi_do.toFixed(5)}, ${p.kinh_do.toFixed(5)}`;change();scheduleDraw()}
function applyScenario(key){let k=data.kich_ban.find(s=>s.ma_kich_ban===key);if(!k)return;setPoint('o',places.get(k.diem_di.ma));setPoint('d',places.get(k.diem_den.ma));$('time').value=k.gio_khoi_hanh_du_kien.slice(0,5);fit(false)}
$('scenario').onchange=()=>applyScenario($('scenario').value);$('origin').onchange=()=>{setPoint('o',places.get($('origin').value));fit(false);$('scenario').value=''};$('destination').onchange=()=>{setPoint('d',places.get($('destination').value));fit(false);$('scenario').value=''};
$('swap').onclick=()=>{if(!O||!D)return;let a=O,b=D;setPoint('o',b,b.ma.startsWith('CUSTOM'));setPoint('d',a,a.ma.startsWith('CUSTOM'));$('scenario').value='';fit(false)};
for(const id of ['time','transfer','walk','fare','schedule','radius','duration'])$(id).addEventListener('input',change);
$('sourceInfo').onclick=()=>$('about').showModal();$('closeAbout').onclick=()=>$('about').close();$('form').addEventListener('submit',e=>{e.preventDefault();search()});
$('paretoToggle').onchange=()=>search(true,true);
async function search(reuse=false,keepSelected=false){if(loading)return;if(!O||!D){$('error').textContent='Chọn điểm xuất phát và điểm đến trước khi tìm.';return;}clearTimeout(timer);let w=wValues();if(!w.some(Boolean)){change();$('error').textContent='Tổng trọng số phải lớn hơn 0.';return}if(!$('form').reportValidity())return;loading=true;const controls=[...$('form').querySelectorAll('input, select, button')];controls.forEach(e=>e.disabled=true);$('searchBtn').disabled=true;$('searchBtn').textContent='Đang tính lộ trình…';$('error').textContent='';$('resultCount').textContent='Đang tìm trên đồ thị…';const keep=keepSelected?results[selected]?.id_hanh_trinh:null;let payload={loc_pareto:$('paretoToggle').checked,diem_di:[O.vi_do,O.kinh_do],diem_den:[D.vi_do,D.kinh_do],gio:$('time').value,chuyen_tuyen:+$('transfer').value,di_bo:+$('walk').value,ngan_sach:+$('fare').value,thoi_gian:+$('duration').value,ban_kinh:+$('radius').value,trong_so:w,che_do:$('schedule').value};try{if(last)change();$('resultCount').textContent='Đang tìm trên đồ thị…';beginFlow(payload);if(reuse===true)payload.tai_su_dung=true;let j=await streamSearch(payload);last=j;results=j.phuong_an;selected=Math.max(0,keep?results.findIndex(r=>r.id_hanh_trinh===keep):0);showAll=selected>=0&&results[selected]?.vi_tri_hien_thi>j.so_hien_thi_ban_dau;dirty=false;finishFlow(j);renderResults();fit(!!results.length)}catch(e){failFlow(e.message);$('error').textContent=e.message;$('resultCount').textContent='Lỗi tìm kiếm'}finally{loading=false;controls.forEach(e=>e.disabled=false);$('searchBtn').disabled=false;$('searchBtn').textContent='Tìm lộ trình';$('runFlow').disabled=false;if(!dirty&&last&&wValues().join(',')!==w.join(','))weightChanged()}}
function busTags(r){return r.tuyen.map((t,i)=>`${i?'<span class="arrow">→</span>':''}<span class="busTag" style="background:${colors[i%colors.length]}">${esc(t)}</span>`).join('')}
function displayedRoutes(all=false){
    const order=last?.thu_tu_hien_thi||results.map(r=>r.hang);
    return order.slice(0,all?order.length:(last?.so_hien_thi_ban_dau??6)).map(hang=>results[hang-1]);
}
function renderResults(){let n=results.length,tk=last.thong_ke;$('resultCount').textContent=n?`${n} phương án`:'Không có phương án';$('export').disabled=!n;
$('paretoMode').textContent=`Lọc Pareto: ${last.loc_pareto?'Bật':'Tắt'} — ${n} phương án`+
    (last.loc_pareto&&n<=3&&tk.so_bi_troi?' · Bạn có thể tắt lọc Pareto để xem thêm các lộ trình khả thi.':'');
const shown=last.so_hien_thi_ban_dau??6;

$('resultList').innerHTML=n?displayedRoutes(showAll).map(r=>{
    const i=r.hang-1;
    const labels=i===0?['Đề xuất']:[];
    for(const [key,label] of [['T','Nhanh nhất'],['C','Tiết kiệm nhất'],['D','Ít đi bộ nhất'],['N','Ít chuyển tuyến nhất']])
        if(results.every(x=>r[key]<=x[key]) && results.some(x=>r[key]<x[key]))labels.push(label);
    if(!labels.length)labels.push('Phương án thay thế');
    return `<button class="result ${i===selected?'active':''}" data-idx="${i}" aria-pressed="${i===selected}">
    ${labels.length?`<span class="trip-card-label">${labels.join(' · ')}</span>`:''}
    <div class="trip-card-top"><strong>${f1(r.T)} phút</strong><span>Đến ${esc(r.gio_den.slice(0,5))}</span></div>
    <div class="trip-timeline"><span>Đi bộ</span><span>›</span>${busTags(r)}<span>›</span><span>Đi bộ</span></div>
    <div class="trip-card-foot">${fmt(r.C)} đ · Đi bộ ${fmt(r.D)} m · ${r.N?r.N+' lần chuyển':'Không chuyển tuyến'}</div></button>`;
}).join('')+(n>shown?`<button class="moreResults" id="moreResults">${showAll?'Thu gọn':`Xem thêm lộ trình (${n-shown})`}</button>`:''):`<div class="empty">${esc(last.thong_bao)}<br>Thử đổi giờ đi hoặc điều kiện tìm kiếm.</div>`;
$('resultList').querySelectorAll('.result').forEach(b=>b.onclick=()=>choose(+b.dataset.idx));if($('moreResults'))$('moreResults').onclick=()=>{showAll=!showAll;if(!showAll&&!displayedRoutes().includes(results[selected]))selected=0;renderResults();fit(true)};
$('compare').innerHTML=n?`<table><thead><tr><th>Hạng</th><th>Tuyến</th><th>Thời gian (phút)</th><th>Chuyển tuyến</th><th>Đi bộ (m)</th><th>Chi phí (đ)</th><th>S⁺</th><th>S⁻</th><th>q</th></tr></thead><tbody>${results.map((r,i)=>`<tr data-idx="${i}" class="${i===selected?'active':''}"><td>${r.hang}</td><td>${esc(r.tuyen.join(' → '))}</td><td>${f1(r.T)}</td><td>${r.N}</td><td>${fmt(r.D)}</td><td>${fmt(r.C)}</td><td>${f4(r.S_tot)}</td><td>${f4(r.S_xau)}</td><td>${f4(r.q)}</td></tr>`).join('')}</tbody></table>`:'<p class="empty">Không có phương án để so sánh.</p>';$('compare').querySelectorAll('tbody tr').forEach(tr=>tr.onclick=()=>choose(+tr.dataset.idx));
let c=last.topsis;$('calcBody').innerHTML=`<p>Đồ thị: ${fmt(data.thong_ke.dinh)} đỉnh trạng thái; ${fmt(data.thong_ke.canh_di_xe)} cạnh đi xe; ${fmt(data.thong_ke.canh_di_bo)} cạnh đi bộ; ${fmt(data.thong_ke.canh_len_xe)} cạnh lên xe và ${fmt(data.thong_ke.canh_xuong_xe)} cạnh xuống xe (biểu diễn ngầm).</p><p>Số vòng tìm: ${tk.so_vong}; điểm dừng gần điểm đi/đến: ${tk.so_diem_gan_di}/${tk.so_diem_gan_den}; ứng viên trước lọc: ${fmt(tk.so_ung_vien)}; số lần giới hạn nhãn: ${fmt(tk.nhan_cat_gioi_han)}. Kết quả Pareto chỉ trên tập ứng viên tìm được.</p>${n?`<div class="formula">rᵢⱼ = mᵢⱼ / √Σₖ mₖⱼ² &nbsp; · &nbsp; vᵢⱼ = wⱼ × rᵢⱼ &nbsp; · &nbsp; qᵢ = Sᵢ⁻ / (Sᵢ⁺ + Sᵢ⁻)</div><p>Trọng số chuẩn hóa (T, N, D, C): ${c.trong_so.map(f4).join(' · ')}.</p><p>Chuẩn cột: ${c.chuan.map(f4).join(' · ')}. Nghiệm tốt: ${c.ly_tuong_tot.map(f4).join(' · ')}. Nghiệm xấu: ${c.ly_tuong_xau.map(f4).join(' · ')}.</p><div class="tablewrap"><table><thead><tr><th>Hạng</th><th>v(T)</th><th>v(N)</th><th>v(D)</th><th>v(C)</th></tr></thead><tbody>${results.map(r=>`<tr><td>${r.hang}</td>${r.ma_tran_co_trong_so.map(x=>`<td>${f4(x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:''}<p>${esc(last.canh_bao)}</p>`;renderJourney()}
function choose(i){
    selected=i;
    if(!showAll&&!displayedRoutes().includes(results[i])){showAll=true;renderResults()}
    $('resultList').querySelectorAll('.result').forEach(b=>{
        const active=+b.dataset.idx===i;
        b.classList.toggle('active',active);b.setAttribute('aria-pressed',active);
    });
    $('compare').querySelectorAll('tbody tr').forEach((r,j)=>r.classList.toggle('active',i===j));
    renderJourney();fit(true);
}
function renderJourney(){
    const r=results[selected];
    $('journey').innerHTML=r?`<h3>Chi tiết phương án ${selected+1} · Đến ${esc(r.gio_den.slice(0,5))}</h3>`+r.chang.map((leg,i)=>{
        const bus=leg.loai==='xe_buyt';
        const title=bus?`Lên tuyến ${esc(leg.so_hieu)} tại ${esc(leg.ten_dau)}`:`Đi bộ ${fmt(leg.khoang_cach)} m đến ${esc(leg.ten_cuoi)}`;
        const description=bus?`${esc(leg.bat_dau.slice(0,5))} · ${esc(leg.ten_tuyen)} · ${esc(leg.chieu)}<br>Chờ ${f1(leg.giay_cho/60)} phút${leg.giay_dem?' · Đệm chuyển '+f1(leg.giay_dem/60)+' phút':''} · Qua ${leg.so_chang} chặng<br>Xuống tại ${esc(leg.ten_cuoi)} lúc ${esc(leg.ket_thuc.slice(0,5))}`:`${f1(leg.giay/60)} phút · ${esc(leg.bat_dau.slice(0,5))}–${esc(leg.ket_thuc.slice(0,5))} · Ước lượng`;
        return `<button type="button" class="trip-step" data-step="${i}"><span class="trip-step-icon">${bus?esc(leg.so_hieu):'Bộ'}</span><span><strong>${title}</strong><small>${description}</small></span></button>`;
    }).join(''):'';
    $('journey').querySelectorAll('[data-step]').forEach(b=>b.onclick=()=>focusLeg(r.chang[+b.dataset.step]));
    scheduleDraw();
}
$('export').onclick=()=>{if(!results.length)return;let rows=['Hang,Tuyen,ThoiGianPhut,SoLanChuyenTuyen,KhoangCachMet,ChiPhiVND,DiemTOPSIS,LocPareto,ViTriHienThi',...results.map(r=>[r.hang,'"'+r.tuyen.join(' -> ')+'"',r.T.toFixed(4),r.N,r.D.toFixed(2),r.C,r.q.toFixed(6),last.loc_pareto?'Bật':'Tắt',r.vi_tri_hien_thi].join(','))];let a=document.createElement('a'),u=URL.createObjectURL(new Blob(['\ufeff'+rows.join('\r\n')],{type:'text/csv;charset=utf-8'}));a.href=u;a.download='ket_qua_topsis.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};
async function init(){try{let r=await fetch('/api/init');if(!r.ok)throw Error('Không đọc được CSDL');data=await r.json();for(let s of data.kich_ban)for(let p of [s.diem_di,s.diem_den])places.set(p.ma,p);let opts=[...places.values()].map(p=>`<option value="${esc(p.ma)}">${esc(p.ten)}</option>`).join('');$('origin').innerHTML=opts;$('destination').innerHTML=opts;$('scenario').innerHTML='<option value="">Tùy chỉnh</option>'+data.kich_ban.map(s=>`<option value="${esc(s.ma_kich_ban)}">${esc(s.ma_kich_ban)} · ${esc(s.diem_di.ten)} → ${esc(s.diem_den.ten)}</option>`).join('');$('status').textContent='CSDL sẵn sàng';$('serviceDate').value=data.ngay_demo.split('-').reverse().join('/');initializePlaces();mapResource('/street_index.json').then(items=>{localNamedStreets=items;initializePlaces()}).catch(()=>{});setupPassengerMap();locationControl('o','origin');locationControl('d','destination');const requested=new URLSearchParams(location.search).get('kich_ban');
const key=data.kich_ban.some(s=>s.ma_kich_ban===requested)?requested:'KB02';
$('scenario').value=key;applyScenario(key);await search()}catch(e){$('status').textContent='Lỗi nạp CSDL';$('error').textContent=e.message}}

// Workflow quan sát được: mỗi sự kiện được phát tại đúng bước thực thi backend.
const flowDefs=[
 ['vao','01','Tiếp nhận yêu cầu','Tọa độ, giờ, giới hạn và trọng số.'],
 ['csdl','02','CSDL & đồ thị','Dùng lại đồ thị đã nạp và lịch chuyến.'],
 ['tram','03','Tìm trạm gần','Bán kính và khoảng cách đi bộ.'],
 ['tim','04','Tìm hành trình','Mỗi vòng tương ứng một lượt lên xe.'],
 ['hop_le','05','Ràng buộc & loại trùng','Kiểm tra điểm đến và hợp nhất hành trình gần giống.'],
 ['pareto','06','Lọc Pareto tùy chọn','Giữ tập khả thi hoặc loại phương án bị vượt trội.'],
 ['topsis','07','Tính TOPSIS','Chuẩn hóa, nghiệm lý tưởng, điểm q.'],
 ['ra','08','Kết quả','Xếp hạng và đề xuất hành trình.']
];
let flowData={},flowSelected='vao',flowStarted=false,flowEvents=[],flowStale=false,activeView='user';
const statusLabel={idle:'Chờ',running:'Đang chạy',done:'Hoàn tất',skipped:'Bỏ qua',failed:'Lỗi'};
const viewURLs={user:'/',flow:'/workflow',db:'/database'};
function setView(view,historyEntry=true){
    activeView=view;
    for(const [key,id,tab] of [['user','userView','tabUser'],['flow','workflowView','tabFlow'],['db','databaseView','tabDb']]){
        $(id).hidden=key!==view;
        $(tab).classList.toggle('active',key===view);
        $(tab).setAttribute('aria-pressed',key===view);
    }
    if(historyEntry && location.pathname!==viewURLs[view])history.pushState(null,'',viewURLs[view]);
    if(view==='user')requestAnimationFrame(()=>{resize();if(passengerMap&&O&&!passengerMap.getBounds().contains(pointCoords(O)))fit(true)});
    else if(view==='flow')renderFlow();
    else openDatabase();
}
function routeView(){setView(Object.keys(viewURLs).find(key=>viewURLs[key]===location.pathname)||'user',false)}
window.addEventListener('popstate',routeView);
$('tabDb').onclick=()=>setView('db');

$('tabUser').onclick=()=>setView('user');$('tabFlow').onclick=()=>setView('flow');$('backUser').onclick=()=>setView('user');$('runFlow').onclick=()=>search();$('exportFlow').onclick=()=>{let a=document.createElement('a'),url=URL.createObjectURL(new Blob([JSON.stringify({yeu_cau:$('flowRequest').textContent,trang_thai:$('flowState').textContent,su_kien:flowEvents},null,2)],{type:'application/json'}));a.href=url;a.download='nhat_ky_quy_trinh.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
function markFlowStale(){if(flowStarted){flowStale=true;$('exportFlow').disabled=true;$('flowState').textContent='Yêu cầu đã thay đổi · chạy lại để cập nhật'}}
function beginFlow(payload){flowStarted=true;flowStale=false;flowData={};flowEvents=[];flowSelected='vao';$('flowState').textContent='Đang xử lý…';$('flowRequest').textContent=`${O.ten} → ${D.ten} · ${payload.gio}`;$('runFlow').disabled=true;$('exportFlow').disabled=true;renderFlow()}
function acceptEvent(e){flowEvents.push(e);let old=flowData[e.nut]||{progress:[]};if(e.trang_thai==='progress'){old.progress.push(e.du_lieu);old.status='running';old.ms=e.ms}else{old.status=e.trang_thai;old.ms=e.ms;if(e.trang_thai==='running'){old.input=e.du_lieu;old.start=e.ms}else old.output=e.du_lieu}flowData[e.nut]=old;renderFlow()}
function finishFlow(j){$('exportFlow').disabled=false;$('flowState').textContent=j.phuong_an.length?`Hoàn tất · ${fmt(j.phuong_an.length)} phương án`:'Hoàn tất · không có hành trình';renderFlow()}
function failFlow(msg){$('exportFlow').disabled=!flowEvents.length;let id=flowDefs.find(x=>flowData[x[0]]?.status==='running')?.[0]||'vao';flowData[id]={...(flowData[id]||{}),status:'failed',output:{loi:msg}};$('flowState').textContent='Lỗi: '+msg;renderFlow()}
async function streamSearch(payload){let res=await fetch('/api/search-stream',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});if(!res.ok){let err=await res.json();throw Error(err.loi||'Không thể tìm kiếm.')}let result,buf='';const decoder=new TextDecoder();function handle(line){if(!line.trim())return;let e=JSON.parse(line);if(e.loai==='nut')acceptEvent(e);else{flowEvents.push(e);if(e.loai==='ket_qua')result=e.du_lieu;else if(e.loai==='loi')throw Error(e.loi)}}if(res.body?.getReader){let reader=res.body.getReader();try{for(;;){let {value,done}=await reader.read();if(done)break;buf+=decoder.decode(value,{stream:true});let lines=buf.split('\n');buf=lines.pop();for(let line of lines)handle(line)}buf+=decoder.decode();handle(buf)}finally{reader.releaseLock()}}else{for(let line of (await res.text()).split('\n'))handle(line)}if(!result)throw Error('Luồng xử lý bị ngắt trước khi có kết quả.');return result}
function nodeMeta(id,o){let v=o?.output||{},p=o?.progress||[];if(o?.status==='running'&&p.length)return `Đã chạy ${p.length} vòng`;if(o?.status!=='done')return '';if(id==='csdl')return `${fmt(v.dinh)} đỉnh`;if(id==='tram')return `${v.so_tram_gan_di} / ${v.so_tram_gan_den} trạm`;if(id==='tim')return `${v.cac_vong.length} vòng · ${fmt(v.so_ung_vien)} ứng viên`;if(id==='pareto')return `${fmt(v.so_pareto)} phương án`;if(id==='topsis')return `${v.ma_tran.length} điểm q`;if(id==='ra')return `${v.so_phuong_an} kết quả`;return 'Yêu cầu hợp lệ'}
function renderFlow(){let board=$('flowBoard');board.innerHTML=flowDefs.map(([id,no,title,desc],i)=>{let o=flowData[id],st=o?.status||'idle';return (i?`<span class="flowEdge ${flowData[flowDefs[i-1][0]]?.status==='done'?'done':''}"></span>`:'')+`<button class="flowNode ${st} ${id===flowSelected?'selected':''}" data-node="${id}" aria-pressed="${id===flowSelected}"><span class="flowIcon">${no}</span><b>${title}</b><small>${desc}</small><span class="nodeMeta">${statusLabel[st]}${nodeMeta(id,o)?' · '+nodeMeta(id,o):''}</span>${o?.start!==undefined&&o?.status==='done'?`<small>${Math.max(0,o.ms-o.start)} ms</small>`:''}</button>`}).join('');board.querySelectorAll('button').forEach(b=>b.onclick=()=>{flowSelected=b.dataset.node;renderFlow()});renderInspector()}
function statGrid(items){return `<div class="inspectGrid">${items.map(([k,v])=>`<div class="inspectStat"><strong>${esc(v)}</strong><span>${esc(k)}</span></div>`).join('')}</div>`}
function gridTable(head,rows){return `<div class="tablewrap"><table><thead><tr>${head.map(x=>`<th>${esc(x)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(x=>`<td>${esc(x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`}
function rawDetails(title,value){return value===undefined?'':`<details class="flowDetails"><summary>${title}</summary><pre>${esc(JSON.stringify(value,null,2))}</pre></details>`}
function renderInspector(){let def=flowDefs.find(x=>x[0]===flowSelected),o=flowData[flowSelected],v=o?.output,st=o?.status||'idle';$('inspectTitle').textContent=def[1]+' · '+def[2];$('inspectDesc').textContent=def[3];$('inspectStatus').textContent=statusLabel[st]+(o?.ms!==undefined?` · t = ${o.ms} ms`:'');if(!o){$('inspectBody').innerHTML='<p>Chưa thực thi bước này.</p>';return}let h='';if((o.status==='skipped'&&flowSelected!=='pareto')||o.status==='failed')h=`<p>${esc(v?.ly_do||v?.loi||'Không thực hiện bước này.')}</p>`;else if(flowSelected==='vao'&&v){h=statGrid([['Giờ xuất phát',v.gio_xuat_phat],['Đi bộ tối đa',fmt(v.di_bo_toi_da_met)+' m'],['Chuyển tuyến tối đa',v.chuyen_tuyen_toi_da],['Ngân sách',fmt(v.ngan_sach_VND)+' đ']])+`<p>Trọng số T, N, D, C: ${v.trong_so_TNDC.join(' / ')}. Ngày lịch: ${esc(v.ngay_du_lieu)}.</p>`}else if(flowSelected==='csdl'&&v){h=statGrid([['Tuyến xe',fmt(v.tuyen)],['Hướng tuyến',fmt(v.huong)],['Điểm dừng',fmt(v.diem_dung)],['Đỉnh trạng thái',fmt(v.dinh)],['Cạnh đi xe',fmt(v.canh_di_xe)],['Cạnh đi bộ',fmt(v.canh_di_bo)],['Chuyến theo chế độ lịch',fmt(v.so_chuyen_theo_che_do)]])+`<p>${esc(v.ghi_chu)}</p>`}else if(flowSelected==='tram'&&v){h=statGrid([['Trạm gần điểm đi',v.so_tram_gan_di],['Trạm gần điểm đến',v.so_tram_gan_den]])+`<p>${esc(v.phuong_phap)}</p>`;for(let [title,a] of [['10 trạm gần điểm đi nhất',v['10_tram_gan_di_nhat']],['10 trạm gần điểm đến nhất',v['10_tram_gan_den_nhat']]])h+=`<h3>${title}</h3>`+gridTable(['Mã','Tên trạm','Đi bộ (m)'],a.map(x=>[x.ma,x.ten,f1(x.khoang_cach_met)]))}else if(flowSelected==='tim'){let a=v?.cac_vong||o.progress||[];h=statGrid([['Vòng đã xử lý',a.length],['Ứng viên',v?.so_ung_vien??a.reduce((s,x)=>s+x.ung_vien_moi,0)],['Lần cắt nhãn',v?fmt(v.nhan_cat_gioi_han):'Đang tính']])+`<h3>Thống kê từng vòng tìm đường</h3>`+gridTable(['Vòng','Trạm đầu','Nhãn đầu','Trạm đến','Nhãn đến','Ứng viên mới','ms'],a.map(x=>[x.vong,x.so_tram_dau,x.so_nhan_dau,x.so_tram_den,x.so_nhan_den,x.ung_vien_moi,x.thoi_gian_ms]))+`<p>${esc(v?.ghi_chu||'Đang xét lịch chuyến và các ràng buộc.')}</p>`}else if(flowSelected==='hop_le'&&v){
h=statGrid([['Đã xét hoàn tất',v.so_sinh],['Khả thi',v.so_kha_thi],['Loại do ràng buộc cuối',v.so_loai_rang_buoc],['Trùng hoặc gần trùng',v.so_trung],['Sau loại trùng',v.so_sau_loai_trung],['Chuỗi tuyến phân biệt',v.so_chuoi_tuyen]])+
`<p>Ngân sách, thời gian và số lượt được kiểm tra trong khi tìm đường. Số loại ở đây chỉ đếm các lần hoàn tất thất bại do quãng đi bộ hoặc thời lượng.</p>`;
}else if(flowSelected==='pareto'&&v){h=statGrid([['Khả thi sau loại trùng',v.so_ung_vien],['Biên Pareto',v.so_pareto],['Bị vượt trội',v.so_bi_troi],['Đã loại do Pareto',v.so_loai_pareto],['Đưa vào TOPSIS',v.so_vao_topsis]])+
`<p>${esc(v.ly_do||'Đã áp dụng lọc Pareto trên tập ứng viên tìm được.')}</p><h3>Ma trận quyết định đưa vào TOPSIS</h3>`+
gridTable(['Tuyến','T (phút)','N (lần)','D (m)','C (đ)'],v.ma_tran_quyet_dinh.map(x=>[x.tuyen.join(' → '),f1(x.T),x.N,fmt(x.D),fmt(x.C)]));
if(v.vi_du_vuot_troi?.length)h+='<h3>Ví dụ phương án vượt trội</h3>'+gridTable(['Tuyến tốt hơn và T/N/D/C','Tuyến bị vượt trội và T/N/D/C'],v.vi_du_vuot_troi.map(example=>[example.tot_hon,example.bi_troi].map(x=>x.tuyen.join(' → ')+' ('+[f1(x.T),x.N,fmt(x.D),fmt(x.C)].join(' / ')+')')));
}else if(flowSelected==='topsis'&&v){h=`<div class="formula">rᵢⱼ = mᵢⱼ / √Σₖ mₖⱼ²; vᵢⱼ = wⱼ × rᵢⱼ; qᵢ = Sᵢ⁻ / (Sᵢ⁺ + Sᵢ⁻)</div><h3>Chuẩn hóa và nghiệm lý tưởng</h3>`+gridTable(['Đại lượng','T','N','D','C'],[['Trọng số',...v.trong_so.map(f4)],['Chuẩn cột',...v.chuan.map(f4)],['Lý tưởng tốt',...v.ly_tuong_tot.map(f4)],['Lý tưởng xấu',...v.ly_tuong_xau.map(f4)]])+`<h3>Ma trận chuẩn hóa</h3>`+gridTable(['Hạng','Vị trí hiển thị','Tuyến','r(T)','r(N)','r(D)','r(C)'],v.ma_tran.map(x=>[x.hang,x.vi_tri_hien_thi,x.tuyen.join(' → '),...x.ma_tran_chuan_hoa.map(f4)]))+`<h3>Ma trận có trọng số và kết quả xếp hạng</h3>`+gridTable(['Hạng','Tuyến','v(T)','v(N)','v(D)','v(C)','S⁺','S⁻','q'],v.ma_tran.map(x=>[x.hang,x.tuyen.join(' → '),...x.ma_tran_co_trong_so.map(f4),f4(x.S_tot),f4(x.S_xau),f4(x.q)]))}else if(flowSelected==='ra'&&v){let p=v.de_xuat;h=p?`<h3>Đề xuất: tuyến ${esc(p.tuyen.join(' → '))}</h3>`+statGrid([['Thời gian',f1(p.T)+' phút'],['Đi bộ',fmt(p.D)+' m'],['Giá vé',fmt(p.C)+' đ'],['Chuyển tuyến',p.N],['Điểm TOPSIS',f4(p.q)]])+`<p>Giờ đến ${esc(p.gio_den)} · ${v.so_phuong_an} phương án đã xếp hạng · ${v.so_hien_thi_ban_dau} thẻ ban đầu.</p>`:`<p>${esc(v.thong_bao||'Không có hành trình.')}</p>`}else h='<p>Đang xử lý bước này.</p>';let prev=flowDefs[flowDefs.indexOf(def)-1]?.[0];let actualInput=o.input&&Object.keys(o.input).length?o.input:(prev?flowData[prev]?.output:undefined);$('inspectBody').innerHTML=(v?.tai_su_dung?'<p>Dùng lại dữ liệu từ lần tìm cùng điều kiện. TOPSIS được tính lại theo bộ lọc và trọng số hiện hành.</p>':'')+h+rawDetails('Đầu vào / tham số bước này (JSON)',actualInput)+rawDetails('Đầu ra của bước này (JSON)',v)}
$('sheetToggle').onclick=()=>{
    $('sheetContent').hidden=!$('sheetContent').hidden;
    $('sheetToggle').setAttribute('aria-expanded',!$('sheetContent').hidden);
};
renderFlow();routeView();init();
