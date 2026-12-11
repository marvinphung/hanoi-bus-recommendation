'use strict';
const normalizedPlace = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').replace(/[^a-z0-9 ]+/g,' ').replace(/\s+/g,' ').trim();
const placeAliases = {'HUST_DCV':'hust bk bach khoa', 'UET_E3':'uet vnu truong dai hoc cong nghe', 'DHBK':'bách khoa đại cồ việt', 'HO_GUOM':'hồ hoàn kiếm bờ hồ', 'LONG_BIEN':'aeon mall long bien', 'CAU_GIAY':'công viên cầu giấy', 'HO_TAY_THANH_NIEN':'hồ tây đường thanh niên'};
let placeIndex=[], localNamedStreets=[];
function initializePlaces(){
    const used=new Set();
    const indexed=[];
    function add(p,description){
        const key=normalizedPlace(p.ten)+' '+p.vi_do.toFixed(4)+' '+p.kinh_do.toFixed(4);
        if(used.has(key))return;
        used.add(key);
        indexed.push({p,description,words:normalizedPlace(p.ten+' '+(placeAliases[p.ma]||''))});
    }
    for(const p of places.values())add(p,'Địa điểm Hà Nội');
    for(const [id,name,x,y] of data.diem_dung)add({ma:'STOP_'+id,ten:name,vi_do:y,kinh_do:x},'Điểm dừng xe buýt');
    for(const [name,x,y] of localNamedStreets)add({ten:name,vi_do:y,kinh_do:x},'Vị trí tham khảo trên đường · OSM');
    placeIndex=indexed;
}
function hidePlaceMatches(){
    for(const id of ['origin','destination'])$(id+'Matches').hidden=true;
}
function locationControl(which,id){
    const input=$(id+'Query'), box=$(id+'Matches');
    let revision=0;
    function button(label,description,action){
        const btn=document.createElement('button');
        btn.setAttribute('type','button');
        btn.append(document.createTextNode(label));
        if(description){const small=document.createElement('small');small.textContent=description;btn.append(small)}
        btn.onclick=action;box.append(btn);
    }
    function note(message){const p=document.createElement('p');p.textContent=message;box.append(p)}
    function choosePlace(p){
        revision++;
        setPoint(which,p,!places.has(p.ma));$('scenario').value='';fit(false);hidePlaceMatches();
    }
    async function online(query,version){
        box.replaceChildren();note('Đang tìm địa chỉ…');
        try{
            const response=await fetch('/api/geocode?q='+encodeURIComponent(query),{signal:AbortSignal.timeout(6500)});
            const payload=await response.json();
            if(!response.ok)throw Error(payload.loi);
            if(version!==revision)return;
            box.replaceChildren();
            if(!payload.dia_diem.length)note('Không tìm được địa chỉ trong vùng Hà Nội.');
            for(const p of payload.dia_diem)button(p.ten,p.mo_ta||'Từ OpenStreetMap',()=>choosePlace(p));
        }catch(error){
            if(version!==revision)return;
            box.replaceChildren();
            note(error.name==='TimeoutError'?'Tra cứu quá thời gian. Hãy chọn trên bản đồ.':error.message);
            button('Về kết quả cục bộ','',()=>render());
        }
    }
    function render(){
        const version=++revision;
        const query=input.value.trim(), key=normalizedPlace(query);
        box.replaceChildren();box.hidden=key.length<2;
        if(box.hidden)return;
        const matches=placeIndex.filter(x=>key.split(' ').every(word=>x.words.includes(word)))
            .sort((a,b)=>(+b.words.startsWith(key)- +a.words.startsWith(key))).slice(0,7);
        for(const match of matches)button(match.p.ten,match.description,()=>choosePlace(match.p));
        if(!matches.length){
            note('Không có kết quả cục bộ.');
            const street=key.replace(/^\d+[a-z]?\s+/,'').replace(/\s+ha noi$/,'');
            if(street!==key&&street.length>=4){
                const approximate=placeIndex.filter(x=>x.description.startsWith('Vị trí tham khảo')&&x.words.includes(street)).slice(0,2);
                for(const item of approximate)button(item.p.ten,'Vị trí tham khảo trên đường, chưa xác minh số nhà',()=>choosePlace(item.p));
            }
        }
        if(query.length>=3 && query.length<=160)button('Tìm địa chỉ trực tuyến','Tra cứu bằng OpenStreetMap qua Photon',()=>online(query,version));
    }
    input.addEventListener('input',()=>{
        if(which==='o')O=null;else D=null;
        $(id).value='';$('scenario').value='';
        change();render();
    });
    input.onkeydown=e=>{
        if(e.key==='Escape'){box.hidden=true;return}
        if(e.key==='ArrowDown'&&!box.hidden){e.preventDefault();box.querySelector('button')?.focus()}
        if(e.key==='Enter'&&!box.hidden){e.preventDefault();box.querySelector('button')?.click()}
    };
    box.addEventListener('keydown',e=>{
        const items=[...box.querySelectorAll('button')];
        const index=items.indexOf(document.activeElement);
        if(e.key==='ArrowDown'){e.preventDefault();items[index+1]?.focus()}
        if(e.key==='ArrowUp'){e.preventDefault();(items[index-1]||input).focus()}
        if(e.key==='Escape'){input.focus();box.hidden=true}
    });
    document.addEventListener('pointerdown',e=>{if(!input.parentElement.contains(e.target))box.hidden=true});
}
