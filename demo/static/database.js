'use strict';
let dbSchema,dbInfo,dbLoad,dbGraph,dbTableName,dbTab='data',dbState,dbRows,dbTurn=0,dbExpanded=true,domainMap;
const dbURL='/api/database/';
const entityKinds={TUYEN_DUONG:['routes','MA_TUYEN'],DIEM_DUNG:['stops','MA_DIEM_DUNG'],HUONG_TUYEN:['patterns','MA_HUONG'],KET_NOI_DI_BO:['walks','MA_KET_NOI']};
const dbElement = id=>document.getElementById(id);
const dbText = (id,value)=>{dbElement(id).textContent=value};
function dbMessage(error=''){dbText('dbNotice',error instanceof Error?error.message:error)}
async function dbFetch(path){
    const response=await fetch(dbURL+path);
    const json=await response.json();
    if(!response.ok)throw Error(json.loi||'Không đọc được dữ liệu.');
    return json;
}
function dbShow(section){
    for(const name of ['Overview','Erd','Table'])dbElement('db'+name).hidden=name!==section;
}
function tableList(){
    const q=dbElement('dbTableSearch').value.trim().toUpperCase();
    dbElement('dbTables').innerHTML=visibleSchema().filter(t=>t.name.includes(q))
        .map(t=>`<button type="button" data-table="${esc(t.name)}" class="${t.name===dbTableName?'active':''}">${esc(t.name)}<small>${t.core?'Nghiệp vụ':'Bổ trợ'} · ${fmt(dbInfo.counts[t.name])} dòng</small></button>`).join('');
    dbElement('dbTables').querySelectorAll('button').forEach(b=>b.onclick=()=>selectTable(b.dataset.table));
    if(dbGraph)dbGraph.nodes().forEach(node=>node.toggleClass('dim',!!q&&!node.id().includes(q)));
}
function openDatabase(){
    if(dbLoad){
        dbLoad.then(()=>{if(!dbElement('dbErd').hidden)dbGraph?.resize()}).catch(()=>{});
        return;
    }
    dbMessage('Đang đọc cấu trúc SQLite…');
    dbLoad=Promise.all([dbFetch('overview'),dbFetch('schema')]).then(([info,schema])=>{
        dbInfo=info;dbSchema=schema.tables.filter(t=>!t.system);
        tableList();dbMessage();showErd();
    }).catch(error=>{dbLoad=null;dbMessage(error)});
}
function dbGrid(rows, columns=Object.keys(rows[0]||{})){
    if(!rows.length)return '<p>Không có bản ghi.</p>';
    return `<div class="db-scroll"><table><thead><tr>${columns.map(k=>`<th>${esc(k)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${columns.map(k=>`<td>${row[k]==null?'<span class="null">NULL</span>':esc(row[k])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function downloadFile(filename,content,type='text/plain;charset=utf-8'){
    const url=URL.createObjectURL(new Blob([content],{type}));
    const link=document.createElement('a');link.href=url;link.download=filename;link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function visibleSchema(){
    return dbSchema.filter(t=>dbElement('erdMode').value==='all'||t.core);
}
function relationships(table){
    return dbSchema.flatMap(t=>t.foreign_keys.map(f=>({...f,source:t.name})))
        .filter(f=>f.source===table||f.target===table);
}
function cardinality(f){return `${f.parent_min}..1 / 0..${f.children_max}`}
function relationHTML(list,table){
    return list.length?list.map(f=>{
        const other=f.source===table?f.target:f.source;
        return `<div><button class="db-link" data-table="${esc(other)}">${esc(other)}</button>
        ${esc(f.source)} (${esc(f.pairs.map(([x])=>x).join(', '))}) → ${esc(f.target)}
        (${esc(f.pairs.map(([,y])=>y).join(', '))}) · ${cardinality(f)}</div>`;
    }).join(''):'Không có khóa ngoại khai báo.';
}
function linkTables(section){section.querySelectorAll('[data-table]').forEach(b=>b.onclick=()=>selectTable(b.dataset.table))}
function showErd(){
    if(!dbSchema)return;
    ++dbTurn;dbShow('Erd');
    dbGraph?.destroy();dbGraph=null;
    const current=visibleSchema();const keys=new Set(current.map(t=>t.name));
    tableList();
    const nodes=current.map(t=>{
        const foreign=new Set(t.foreign_keys.flatMap(f=>f.pairs.map(([c])=>c)));
        const details=t.columns.map(c=>[c.pk?'PK'+c.pk:'',foreign.has(c.name)?'FK':'',c.name,c.type].filter(Boolean).join(' '));
        return {data:{id:t.name,text:[t.name,...(dbExpanded?details:[])].join('\n'),height:dbExpanded?46+details.length*14:51,core:t.core?'yes':'no'}};
    });
    const edges=current.flatMap(t=>t.foreign_keys.filter(f=>keys.has(f.target)).map(f=>({data:{
        id:t.name+':'+f.id,source:t.name,target:f.target,text:cardinality(f)
    }})));
    const hidden=dbSchema.reduce((n,t)=>n+t.foreign_keys.length,0)-edges.length;
    dbText('erdScope',current.length+' bảng · '+edges.length+' quan hệ'+
        (hidden?' · Ẩn '+hidden+' quan hệ có bảng ngoài phạm vi nghiệp vụ. Chọn “Toàn bộ cơ sở dữ liệu” để xem.':''));
    dbGraph=cytoscape({
        container:dbElement('erd'),elements:[...nodes,...edges],minZoom:.14,maxZoom:2.5,
        style:[
            {selector:'node',style:{shape:'round-rectangle',width:248,height:'data(height)',label:'data(text)',
                'text-wrap':'wrap','text-max-width':230,'text-halign':'center','text-valign':'center','font-family':'monospace','font-size':11,color:'#132b47','background-color':'#edf4fc','border-width':1.5,'border-color':'#a6b9cf'}},
            {selector:'node[core="yes"]',style:{'background-color':'#dcecff','border-color':'#548dca'}},
            {selector:'edge',style:{width:2,'curve-style':'bezier','line-color':'#839db9','target-arrow-shape':'triangle','target-arrow-color':'#577fae',label:'data(text)','font-size':9,'text-background-color':'#fff','text-background-opacity':1,'text-background-padding':2}},
            {selector:'.dim',style:{opacity:.2}},
            {selector:'.focus',style:{'border-width':3,'border-color':'#155bc0'}}
        ],
        layout:{name:'grid',rows:current.length>12?5:3,avoidOverlap:true,spacingFactor:1.4,fit:true,padding:22},
    });
    dbGraph.on('tap','node',event=>{
        const node=event.target;
        dbGraph.elements().addClass('dim').removeClass('focus');
        node.closedNeighborhood().removeClass('dim');node.addClass('focus');
        const t=dbSchema.find(t=>t.name===node.id());
        const el=dbElement('erdDetail');
        el.innerHTML=`<strong>${esc(t.name)}</strong><button class="db-link" data-table="${esc(t.name)}">Mở bảng</button>`+relationHTML(relationships(t.name),t.name);
        linkTables(el);
    });
    dbGraph.on('tap',event=>{if(event.target===dbGraph)dbGraph.elements().removeClass('dim focus')});
    dbText('erdDetail','');
}
function showOverview(){
    if(!dbInfo)return;
    dbShow('Overview');
    const c=dbInfo.counts;
    const metrics=[['Công nghệ',dbInfo.engine],['Dung lượng',(dbInfo.bytes/1048576).toFixed(1)+' MiB'],['Bảng ứng dụng',dbInfo.user_tables],['Bảng nghiệp vụ',dbSchema.filter(t=>t.core).length],['Bảng bổ trợ',dbSchema.filter(t=>!t.core).length],
        ['Bảng nội bộ',dbInfo.system_tables],['Tuyến',fmt(c.TUYEN_DUONG)],['Hướng',fmt(c.HUONG_TUYEN)],['Điểm dừng',fmt(c.DIEM_DUNG)],
        ['Chặng liên tiếp',fmt(dbInfo.ride_edges)],['Liên kết đi bộ',fmt(c.KET_NOI_DI_BO)],['Chuyến nguồn',fmt(c.CHUYEN_XE)]];
    dbElement('dbOverview').innerHTML=`<div class="db-grid">${metrics.map(([label,v])=>`<div class="db-stat"><strong>${esc(v)}</strong>${label}</div>`).join('')}</div>
       <h2>Nguồn dữ liệu</h2><p>Giờ, giá vé và đường tuyến phục vụ thử nghiệm lịch sử. Nguồn, phương pháp ước lượng và tình trạng từng trường có trong các bảng nguồn gốc.</p>`
       +dbGrid(dbInfo.sources)+dbGrid(dbInfo.metadata);
}
function selectTable(name,filters={}){
    if(!dbSchema?.some(t=>t.name===name))return;
    if(!visibleSchema().some(t=>t.name===name))dbElement('erdMode').value='all';
    dbTableName=name;dbTab='data';
    dbState={page:1,size:25,sort:'',order:'asc',q:'',column:'',filters};
    tableList();renderTable();
}
async function renderTable(){
    if(!dbTableName)return;
    const rev=++dbTurn;
    dbShow('Table');dbMessage();
    dbElement('dbEntity').hidden=true;
    if(domainMap){domainMap.remove();domainMap=null}
    const t=dbSchema.find(t=>t.name===dbTableName);
    dbText('dbTableName',t.name);dbText('dbTableCount',fmt(dbInfo.counts[t.name])+' dòng');
    dbElement('dbTabs').querySelectorAll('button').forEach(x=>x.classList.toggle('active',x.dataset.tab===dbTab));
    const el=dbElement('dbTableBody');
    if(dbTab==='structure'){
        el.innerHTML=dbGrid(t.columns.map(c=>({'Cột':c.name,'Kiểu':c.type,'PK':c.pk||'','FK':t.foreign_keys.some(f=>f.pairs.some(([a])=>a===c.name))?'Có':'','Cho phép NULL':c.required?'Không':'Có','Mặc định':c.dflt_value})));
    }else if(dbTab==='constraints'){
        el.innerHTML=`<h3>Khóa chính</h3><p>${esc(t.primary_key.join(', ')||'Không khai báo')}</p><h3>Chỉ mục và duy nhất</h3>`+
            dbGrid(t.indexes.map(i=>({'Chỉ mục':i.name,'Cột':i.columns.join(', '),'Duy nhất':i.unique?'Có':'Không','Từng phần':i.partial?'Có':'Không'})))+
            '<h3>CHECK</h3>'+t.checks.map(c=>`<pre class="db-sql">${esc(c)}</pre>`).join('')+
            '<h3>Khóa ngoại</h3>'+relationHTML(relationships(t.name).filter(f=>f.source===t.name),t.name);
        linkTables(el);
    }else if(dbTab==='relations'){
        el.innerHTML='<h3>Liên kết khai báo</h3>'+relationHTML(relationships(t.name),t.name);
        linkTables(el);
    }else if(dbTab==='sql'){
        el.innerHTML=`<button class="db-action" id="dbCopySQL">Sao chép SQL</button><pre class="db-sql">${esc(t.sql)}</pre>`;
        dbElement('dbCopySQL').onclick=()=>copyValue(t.sql);
    }else{
        const state=dbState;
        const cols=t.columns.map(c=>c.name);
        const params=new URLSearchParams({page:state.page,size:state.size,order:state.order,q:state.q,column:state.column,filters:JSON.stringify(state.filters)});
        if(state.sort)params.set('sort',state.sort);
        el.innerHTML='<p>Đang đọc bản ghi…</p>';
        try{
            const item=await dbFetch('tables/'+encodeURIComponent(t.name)+'/rows?'+params);
            if(rev!==dbTurn)return;
            dbRows=item.rows;
            const totalPages=Math.max(1,Math.ceil(item.total/item.size));
            const activeFilters=Object.entries(state.filters).map(([k,v])=>esc(k)+' = '+esc(v)).join(' · ');
            el.innerHTML=`<form id="dbFilters" class="db-tools">
              <input type="search" id="dbQuery" placeholder="Tìm giá trị" aria-label="Tìm giá trị" value="${esc(state.q)}" maxlength="160">
              <select id="dbColumn" aria-label="Cột tìm kiếm"><option value="">Mọi cột</option>${cols.map(c=>`<option value="${esc(c)}"${c===state.column?' selected':''}>${esc(c)}</option>`).join('')}</select>
              <button type="submit">Tìm</button><select id="dbSize" aria-label="Số dòng mỗi trang">${[10,25,50,100].map(n=>`<option ${n===state.size?'selected':''}>${n}</option>`).join('')}</select>
              <button type="button" id="dbCsv">CSV trang này</button>${activeFilters?`<button id="dbClearFilter" type="button">Bỏ lọc · ${activeFilters}</button>`:''}</form>
              <div class="db-scroll"><table><thead><tr>${entityKinds[t.name]?'<th>Chi tiết</th>':''}${cols.map(c=>`<th><button type="button" data-sort="${esc(c)}">${esc(c)}${state.sort===c?(state.order==='asc'?' ↑':' ↓'):''}</button></th>`).join('')}</tr></thead>
              <tbody>${item.rows.map((row,i)=>`<tr>${entityKinds[t.name]?`<td><button class="db-link" data-entity="${i}">Mở</button></td>`:''}${cols.map(c=>{
                  const val=row[c];
                  const links=t.foreign_keys.filter(f=>f.pairs.some(([a])=>a===c)&&f.pairs.every(([a])=>row[a]!=null));
                  return `<td>${val==null?'<span class="null">NULL</span>':esc(val)}${val==null?'':`<button class="db-link" data-copy="${esc(c)}" data-row="${i}" title="Sao chép" aria-label="Sao chép ${esc(c)}">⧉</button>`}${links.map(f=>`<button class="db-link" data-fk="${f.id}" data-row="${i}" title="${esc(f.target)}">↗ ${esc(f.target)}</button>`).join('')}</td>`;
              }).join('')}</tr>`).join('')}</tbody></table></div>
              <div class="db-tools"><button id="dbPrev" ${state.page<=1?'disabled':''}>Trang trước</button>
              <span>Trang ${state.page} / ${totalPages} · ${fmt(item.total)} dòng khớp</span><button id="dbNext" ${state.page>=totalPages?'disabled':''}>Trang sau</button></div>`;
            dbElement('dbFilters').onsubmit=e=>{e.preventDefault();state.page=1;state.q=dbElement('dbQuery').value;state.column=dbElement('dbColumn').value;renderTable()};
            dbElement('dbSize').onchange=e=>{state.page=1;state.size=+e.target.value;renderTable()};
            dbElement('dbPrev').onclick=()=>{state.page--;renderTable()};
            dbElement('dbNext').onclick=()=>{state.page++;renderTable()};
            dbElement('dbCsv').onclick=()=>{
                const quote=v=>'"'+String(v??'').replace(/"/g,'""').replace(/^[=+\-@\t\r]/,"'$&")+'"';
                downloadFile(t.name+'.csv','\ufeff'+[cols,...dbRows.map(r=>cols.map(c=>r[c]))].map(r=>r.map(quote).join(',')).join('\r\n'),'text/csv;charset=utf-8');
            };
            if(dbElement('dbClearFilter'))dbElement('dbClearFilter').onclick=()=>{state.filters={};state.page=1;renderTable()};
            el.querySelectorAll('[data-sort]').forEach(b=>b.onclick=()=>{state.order=state.sort===b.dataset.sort&&state.order==='asc'?'desc':'asc';state.sort=b.dataset.sort;state.page=1;renderTable()});
            el.querySelectorAll('[data-copy]').forEach(b=>b.onclick=()=>copyValue(String(dbRows[b.dataset.row][b.dataset.copy])));
            el.querySelectorAll('[data-fk]').forEach(b=>b.onclick=()=>{
                const f=t.foreign_keys.find(f=>f.id===+b.dataset.fk),row=dbRows[b.dataset.row];
                selectTable(f.target,Object.fromEntries(f.pairs.map(([a,c])=>[c,row[a]])));
            });
            el.querySelectorAll('[data-entity]').forEach(b=>b.onclick=()=>showEntity(t.name,dbRows[b.dataset.entity]));
        }catch(error){if(rev===dbTurn){el.replaceChildren();dbMessage(error)}}
    }
}
function copyValue(text){navigator.clipboard.writeText(text).then(()=>dbMessage('Đã sao chép.')).catch(()=>dbMessage('Trình duyệt chưa cho phép sao chép.'))}
function domainStops(map,stops){
    for(const p of stops)L.circleMarker([p.VI_DO,p.KINH_DO],{radius:4,weight:2,fillOpacity:1,fillColor:'white'})
        .bindPopup(namedPopup(p.TEN_DIEM_DUNG,'Mã trạm '+p.MA_DIEM_DUNG)).addTo(map);
}
async function showEntity(table,row){
    const turn=++dbTurn;
    const [kind,key]=entityKinds[table];const holder=dbElement('dbEntity');
    holder.hidden=false;holder.textContent='Đang đọc chi tiết…';
    if(domainMap){domainMap.remove();domainMap=null}
    try{
        const [info,geometryIndex]=await Promise.all([dbFetch(kind+'/'+row[key]),mapResource('/route_geometry.json').catch(()=>null)]);
        if(turn!==dbTurn)return;
        const groups=kind==='routes'?info.patterns:kind==='patterns'?[{...info.record,stops:info.stops,schedules:info.schedules}]:[];
        const stops=groups.length?groups.flatMap(g=>g.stops):kind==='stops'?[info.record]:info.stops;
        holder.innerHTML=`<h3>${esc(row.TEN_TUYEN||row.TEN_DIEM_DUNG||table+' · '+row[key])}</h3>
          <p class="db-caption">Hình tuyến ước lượng theo OSM, nét đứt là chặng dự phòng. Dữ liệu khai thác lịch sử.</p><div id="dbDomainMap"></div>`+
          dbGrid([info.record])+groups.map(g=>`<details><summary>Hướng ${esc(g.CHIEU_DI)} · ${g.stops.length} trạm</summary><h4>Trình tự điểm dừng</h4>${dbGrid(g.stops,['THU_TU','MA_DIEM_DUNG','TEN_DIEM_DUNG','VI_DO','KINH_DO'])}<h4>Lịch và giãn cách</h4>${dbGrid(g.schedules,['KHUNG_GIO','GIO_BAT_DAU','GIO_KET_THUC','GIAN_CACH_PHUT','TRANG_THAI'])}</details>`).join('')+
          [['fares','Giá vé'],['segments','Thời gian chặng'],['trips','Chuyến nguồn (tối đa 100 / '+(info.trip_count||0)+')'],['walks','Liên kết đi bộ (tối đa 100)'],...(kind==='stops'?[['patterns','Hướng và tuyến qua trạm']]:[])].filter(([k])=>info[k]).map(([k,title])=>`<details><summary>${title}</summary>${dbGrid(info[k])}</details>`).join('');
        const {map,mode}=baseMap(dbElement('dbDomainMap'));domainMap=map;
        L.control.zoom({zoomInTitle:'Phóng to',zoomOutTitle:'Thu nhỏ'}).addTo(map);
        mode(true);
        for(const [i,g] of groups.entries()){
            const coords=g.stops.map(p=>[p.KINH_DO,p.VI_DO]);
            for(const piece of roadPieces({toa_do:coords,ma_huong:g.MA_HUONG,thu_tu_dau:g.stops[0]?.THU_TU},geometryIndex))
                L.polyline(piece.points,{color:colors[i%colors.length],weight:4,dashArray:piece.snapped?null:'5 5'}).addTo(map);
        }
        const coords=(stops||[]).map(p=>[p.VI_DO,p.KINH_DO]);
        if(kind==='walks'&&coords.length)L.polyline(coords,{color:'#304a61',dashArray:'2 7'}).addTo(map);
        domainStops(map,stops||[]);
        if(coords.length)map.fitBounds(coords,{padding:[25,25],maxZoom:16});
        holder.scrollIntoView({block:'start'});
    }catch(error){if(turn===dbTurn){holder.textContent=error.message}}
}
dbElement('dbTableSearch').oninput=()=>{if(dbSchema)tableList()};
dbElement('dbOverviewButton').onclick=showOverview;
dbElement('dbErdButton').onclick=showErd;
dbElement('erdMode').onchange=showErd;
dbElement('erdReset').onclick=showErd;
dbElement('erdFit').onclick=()=>dbGraph?.fit(undefined,22);
dbElement('erdExpand').onclick=()=>{dbExpanded=!dbExpanded;dbText('erdExpand',dbExpanded?'Thu gọn cột':'Mở rộng cột');showErd()};
dbElement('erdPng').onclick=()=>{
    const a=document.createElement('a');a.download='luoc-do.png';a.href=dbGraph.png({full:true,bg:'#fff',maxWidth:2800,maxHeight:2800});a.click();
};
dbElement('erdMmd').onclick=()=>{
    const list=visibleSchema(),names=new Set(list.map(t=>t.name));
    const body=['erDiagram'];
    for(const t of list){
        body.push('  '+t.name+' {');
        for(const c of t.columns){
            const marks=[c.pk?'PK':'',t.foreign_keys.some(f=>f.pairs.some(([a])=>a===c.name))?'FK':''].filter(Boolean);
            body.push('    '+(c.type||'ANY').replace(/\W/g,'_')+' '+c.name+(marks.length?' '+marks.join(','):''));
        }
        body.push('  }');
        for(const f of t.foreign_keys.filter(f=>names.has(f.target))){
            body.push(`  ${f.target} ${f.parent_min?'||':'o|'}--${f.children_max===1?'o|':'o{'} ${t.name} : "${f.pairs.map(([a,b])=>a+' → '+b).join(', ')}"`);
        }
    }
    downloadFile('luoc-do.mmd',body.join('\n'));
};
dbElement('dbTabs').querySelectorAll('button').forEach(b=>b.onclick=()=>{dbTab=b.dataset.tab;renderTable()});
