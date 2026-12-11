'use strict';
const toLatLng = ([x,y]) => [y,x];
const mapAttribution = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';
const mapFiles = {};
function mapResource(path) {
    return mapFiles[path] ??= fetch(path).then(r => {
        if (!r.ok) throw Error(path);
        return r.json();
    }).catch(error => {
        delete mapFiles[path];
        throw error;
    });
}
function roadPieces(leg, index) {
    const pieces = [];
    for (let i = 0; i < leg.toa_do.length - 1; i++) {
        const snapped = index?.segments?.[leg.ma_huong + ':' + (leg.thu_tu_dau + i)];
        pieces.push({points: (snapped || leg.toa_do.slice(i,i+2)).map(toLatLng), snapped:!!snapped});
    }
    return pieces;
}
function baseMap(node) {
    const map = L.map(node,{zoomControl:false,minZoom:9,maxZoom:20})
        .setView([21.0278,105.834],13);
    map.attributionControl.setPrefix(false).addAttribution(mapAttribution);
    const roads=L.layerGroup().addTo(map);
    const renderer=L.canvas({padding:0.3});
    let tiles, config, generation=0, localInFlight=false;
    async function local() {
        if (roads.getLayers().length || localInFlight) return;
        localInFlight=true;
        try {
            const background=await mapResource('/ban_do_nen.json');
            for (const kind of [3,2,1,0]) {
                const lines=background.duong.filter(r=>r[0]===kind).map(r=>r[1].map(toLatLng));
                L.polyline(lines,{renderer,color:['#a5a390','#b6b2a4','#c4c1b2','#d2d0c4'][kind],weight:kind===0?2:1,interactive:false}).addTo(roads);
            }
        } finally { localInFlight=false; }
    }
    async function mode(online, notify=()=>{}) {
        const turn=++generation;
        if (tiles) {map.removeLayer(tiles);tiles=null}
        const showLocal=message=>{
            if (turn!==generation) return;
            if (tiles){map.removeLayer(tiles);tiles=null}
            notify(message);
            local().catch(()=>notify('Không tải được nền đường cục bộ'));
        };
        if (!online) {showLocal('Ngoại tuyến · nền đường OSM cục bộ');return}
        notify('Đang tải nền trực tuyến');
        try {
            config ??= await mapResource('/api/map-config');
            if(turn!==generation)return;
            if(!config.tile_url || !config.tile_url.startsWith('https://')){
                showLocal('Ngoại tuyến · nền đường OSM cục bộ');return;
            }
            let hits=0,misses=0;
            const load=L.tileLayer(config.tile_url,{maxNativeZoom:19,maxZoom:20,attribution:esc(config.tile_attribution),detectRetina:false,referrerPolicy:'strict-origin-when-cross-origin'});
            const timeout=setTimeout(()=>{if(!hits&&tiles===load)showLocal('Nền trực tuyến phản hồi chậm · dùng nền cục bộ')},4500);
            load.on('tileload',()=>{
                if(tiles!==load)return;
                hits++;
                clearTimeout(timeout);
                if(map.hasLayer(roads))map.removeLayer(roads);
                notify('Trực tuyến · OpenStreetMap');
            }).on('loading',()=>{hits=0;misses=0})
              .on('tileerror',()=>{
                if(tiles===load && !hits && ++misses>=3){
                    clearTimeout(timeout);
                    showLocal('Nền trực tuyến không khả dụng · dùng nền cục bộ');
                }
              });
            if(!map.hasLayer(roads))map.addLayer(roads);
            tiles=load.addTo(map);
        } catch {showLocal('Nền trực tuyến không khả dụng · dùng nền cục bộ')}
    }
    const ensureMode=(enabled,notify)=>{
        if(!map.hasLayer(roads))map.addLayer(roads);
        return mode(enabled,notify);
    };
    return {map,mode:ensureMode};
}

let passengerMap, stopLayer, selectedLayer, pointsLayer, geometry, resizeObserver;
let pointKey, fallbackCount=0;
function setupPassengerMap() {
    const {map,mode}=baseMap($('map'));
    passengerMap=map;
    stopLayer=L.layerGroup().addTo(map);
    selectedLayer=L.layerGroup().addTo(map);
    pointsLayer=L.layerGroup().addTo(map);
    const notify=text=>{
        $('mapMode').textContent=text;
        $('mapMode').dataset.mode=text.startsWith('Trực tuyến')?'online':text.startsWith('Đang')?'loading':'offline';
    };
    $('onlineMap').onchange=()=>mode($('onlineMap').checked,notify);
    mode(true,notify);
    mapResource('/route_geometry.json').then(index=>{geometry=index;scheduleDraw()}).catch(()=>scheduleDraw());
    $('zoomIn').onclick=()=>map.zoomIn();
    $('zoomOut').onclick=()=>map.zoomOut();
    $('fit').onclick=()=>fit(true);
    $('pickO').onclick=()=>setPick('o');
    $('pickD').onclick=()=>setPick('d');
    for(const id of ['showNetwork','showStops','showAlternatives'])$(id).onchange=scheduleDraw;
    map.on('moveend',drawContext);
    map.on('click contextmenu',e=>{
        if(loading)return;
        const position=e.latlng;
        if(pick){useMapPoint(pick,position);return}
        const box=document.createElement('div');
        box.append(document.createTextNode(position.lat.toFixed(5)+', '+position.lng.toFixed(5)),document.createElement('br'));
        for(const [key,label] of [['o','Đặt điểm đi'],['d','Đặt điểm đến']]){
            const button=document.createElement('button');
            button.type='button';button.textContent=label;button.className='popup-choice';
            button.onclick=()=>useMapPoint(key,position);
            box.append(button);
        }
        L.popup().setLatLng(position).setContent(box).openOn(map);
    });
    resizeObserver=new ResizeObserver(resize);
    resizeObserver.observe($('map'));
}
function resize(){if(passengerMap && $('map').clientWidth)passengerMap.invalidateSize({pan:false});}
function setPick(which){
    pick=pick===which?null:which;
    $('pickO').classList.toggle('active',pick==='o');
    $('pickD').classList.toggle('active',pick==='d');
    $('mapHint').hidden=!pick;
    $('mapHint').textContent=pick?'Chạm bản đồ để đặt '+(pick==='o'?'điểm xuất phát':'điểm đến'):'';
}
function useMapPoint(which,{lat,lng}){
    if(lat<20.4||lat>21.7||lng<105.2||lng>106.4){
        $('mapHint').hidden=false;
        $('mapHint').textContent='Chọn vị trí trong vùng hỗ trợ Hà Nội.';
        return;
    }
    setPoint(which,{ten:lat.toFixed(5)+', '+lng.toFixed(5),vi_do:lat,kinh_do:lng},true);
    $('scenario').value='';
    if(pick)setPick(pick);
    passengerMap.closePopup();
}
function namedPopup(title,subtitle=''){
    const container=document.createElement('div');
    const bold=document.createElement('strong');
    bold.textContent=title;
    container.append(bold);
    if(subtitle)container.append(document.createElement('br'),document.createTextNode(subtitle));
    return container;
}
function pointCoords(p){return [p.vi_do,p.kinh_do]}
function drawPoints(){
    const key=JSON.stringify([O,D]);
    if(key===pointKey)return;
    pointKey=key;pointsLayer.clearLayers();
    for(const [id,p,letter] of [['o',O,'A'],['d',D,'B']]){
        if(!p)continue;
        const marker=L.marker(pointCoords(p),{draggable:true,title:p.ten,alt:p.ten,
            icon:L.divIcon({className:'nav-pin '+(id==='d'?'end':''),html:letter,iconSize:[28,28],iconAnchor:[14,14]})}).addTo(pointsLayer);
        marker.bindPopup(namedPopup(p.ten,p.vi_do.toFixed(5)+', '+p.kinh_do.toFixed(5)));
        marker.on('dragend',()=>{if(loading)marker.setLatLng(pointCoords(p));else useMapPoint(id,marker.getLatLng())});
    }
}
function drawContext(){
    if(!data||!passengerMap||activeView!=='user')return;
    stopLayer.clearLayers();
    const box=passengerMap.getBounds();
    if($('showStops').checked && passengerMap.getZoom()>=14){
        for(const [id,name,x,y] of data.diem_dung.filter(([, ,lon,lat])=>box.contains([lat,lon])).slice(0,220))
            L.circleMarker([y,x],{radius:3,color:'#526784',weight:1,fillOpacity:.7}).bindPopup(namedPopup(name,'Mã trạm '+id)).addTo(stopLayer);
    }
    if($('showNetwork').checked){
        for(const [h,,coords] of data.huong_tuyen){
            if(!coords.some(c=>box.contains(toLatLng(c))))continue;
            const pieces=roadPieces({toa_do:coords,ma_huong:h,thu_tu_dau:1},geometry).filter(x=>x.snapped);
            if(pieces.length)L.polyline(pieces.map(x=>x.points),{color:'#6684a6',opacity:.3,weight:2,interactive:false}).addTo(stopLayer);
        }
    }
}
function addLeg(layer,leg,color,muted,select){
    const ride=leg.loai==='xe_buyt';
    const pieces=ride?roadPieces(leg,geometry):[{points:leg.toa_do.map(toLatLng),snapped:true}];
    const paths=[];
    for(const piece of pieces){
        const dash=ride?(piece.snapped?null:'5 6'):'1 8';
        if(!muted)L.polyline(piece.points,{color:'white',weight:ride?10:6,opacity:.92,interactive:false}).addTo(layer);
        const line=L.polyline(piece.points,{color:muted?'#65798e':color,weight:muted?4:ride?6:4,opacity:muted?.49:.95,dashArray:dash,lineCap:'round'}).addTo(layer);
        if(select)line.on('click',e=>{L.DomEvent.stopPropagation(e);select()});
        else line.bindPopup(namedPopup(ride?'Tuyến '+leg.so_hieu:'Đi bộ ước lượng',leg.ten_dau+' → '+leg.ten_cuoi));
        paths.push(...piece.points);
    }
    if(ride && !muted){
        const label=document.createElement('span');label.className='route-label';label.style.color=color;label.textContent=leg.so_hieu;
        if(paths.length)L.marker(paths[Math.floor(paths.length/2)],{interactive:false,icon:L.divIcon({html:label,className:'',iconSize:[28,22]})}).addTo(layer);
        for(const [i,stop] of leg.diem_dung.entries()){
            const end=i===0||i===leg.diem_dung.length-1;
            L.circleMarker(toLatLng(stop.toa_do),{radius:end?5:2.5,color,fillColor:'white',fillOpacity:1,weight:end?3:1.6})
                .bindPopup(namedPopup(stop.ten,(i===0?'Lên tuyến ':end?'Xuống tuyến ':'Điểm dừng tuyến ')+leg.so_hieu+' · Trạm '+stop.ma)).addTo(layer);
        }
    }
    return ride?pieces.filter(x=>!x.snapped).length:0;
}
function scheduleDraw(){
    if(!passengerMap)return;
    drawPoints();drawContext();
    selectedLayer.clearLayers();
    const active=results[selected];
    if($('showAlternatives').checked)displayedRoutes().slice(0,6).forEach(route=>{
        const i=route.hang-1;
        if(i!==selected)route.chang.filter(x=>x.loai==='xe_buyt').forEach(leg=>addLeg(selectedLayer,leg,'',true,()=>choose(i)));
    });
    fallbackCount=0;
    let n=0;
    for(const leg of active?.chang||[]){
        const bus=leg.loai==='xe_buyt';
        fallbackCount+=addLeg(selectedLayer,leg,bus?colors[n++%colors.length]:'#43586c',false);
    }
    $('geometryStatus').textContent=active?('Khớp đường OSM ước lượng'+(fallbackCount?' · '+fallbackCount+' chặng nét đứt':'')):'';
}
function fit(route=true){
    if(!passengerMap||activeView!=='user')return;
    const coords=[O,D].filter(Boolean).map(pointCoords);
    if(route)for(const leg of results[selected]?.chang||[])coords.push(...leg.toa_do.map(toLatLng));
    if(coords.length){
        const small=matchMedia('(max-width:740px)').matches;
        const h=$('map').clientHeight;
        passengerMap.fitBounds(coords,{paddingTopLeft:small?[38,h*.39]:[76,90],paddingBottomRight:small?[36,h*.33]:[65,75],maxZoom:16,animate:false});
    }
}
function focusLeg(leg){
    const coords=leg.loai==='xe_buyt'?roadPieces(leg,geometry).flatMap(p=>p.points):leg.toa_do.map(toLatLng);
    if(coords.length)passengerMap.fitBounds(coords,{padding:[44,70],maxZoom:17});
}
