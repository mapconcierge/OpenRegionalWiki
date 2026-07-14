const container = document.querySelector('#map');
if (container && window.maplibregl) {
  const dataUrl = container.dataset.geojson;
  const map = new maplibregl.Map({
    container,
    style: 'https://tiles.openfreemap.org/styles/liberty',
    center: [139.6917, 35.6895],
    zoom: 9,
    cooperativeGestures: true
  });
  map.addControl(new maplibregl.NavigationControl(), 'bottom-right');
  let bounds;
  let visible = true;
  map.on('load', async () => {
    try {
      const response = await fetch(dataUrl);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      map.addSource('regional-data', {type: 'geojson', data});
      map.addLayer({id:'regional-fill',type:'fill',source:'regional-data',filter:['==',['geometry-type'],'Polygon'],paint:{'fill-color':'#e7693f','fill-opacity':.25}});
      map.addLayer({id:'regional-line',type:'line',source:'regional-data',filter:['in',['geometry-type'],['literal',['LineString','Polygon']]],paint:{'line-color':'#e7693f','line-width':4}});
      map.addLayer({id:'regional-point',type:'circle',source:'regional-data',filter:['==',['geometry-type'],'Point'],paint:{'circle-radius':8,'circle-color':'#e7693f','circle-stroke-color':'#fff','circle-stroke-width':2}});
      bounds = coordinatesBounds(data);
      if (bounds) map.fitBounds(bounds, {padding:60, maxZoom:15, duration:0});
      ['regional-fill','regional-line','regional-point'].forEach(id => map.on('click', id, event => {
        const props = event.features?.[0]?.properties || {};
        const text = Object.entries(props).slice(0,5).map(([key,value]) => `<strong>${escapeHtml(key)}</strong>: ${escapeHtml(String(value))}`).join('<br>');
        if (text) new maplibregl.Popup().setLngLat(event.lngLat).setHTML(text).addTo(map);
      }));
    } catch (error) {
      container.setAttribute('aria-label', `地図データを読み込めませんでした: ${error.message}`);
    }
  });
  document.querySelector('#fit-map')?.addEventListener('click', () => bounds && map.fitBounds(bounds,{padding:60}));
  document.querySelector('#toggle-layer')?.addEventListener('click', () => {
    visible = !visible;
    ['regional-fill','regional-line','regional-point'].forEach(id => map.getLayer(id) && map.setLayoutProperty(id,'visibility',visible?'visible':'none'));
  });
  const story = document.querySelector('.story');
  if (story) {
    const steps = JSON.parse(story.dataset.story || '[]');
    const observer = new IntersectionObserver(entries => entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      document.querySelectorAll('.story-step').forEach(node => node.classList.remove('active'));
      entry.target.classList.add('active');
      const step = steps[Number(entry.target.dataset.index)] || {};
      if (Array.isArray(step.center)) map.flyTo({center:step.center,zoom:Number(step.zoom||13),bearing:Number(step.bearing||0),pitch:Number(step.pitch||0),essential:false});
    }), {threshold:.65});
    document.querySelectorAll('.story-step').forEach(node => observer.observe(node));
  }
}
function coordinatesBounds(data) {
  const bounds = new maplibregl.LngLatBounds(); let count = 0;
  const walk = value => {
    if (Array.isArray(value) && value.length >= 2 && typeof value[0] === 'number' && typeof value[1] === 'number') { bounds.extend([value[0],value[1]]); count++; }
    else if (Array.isArray(value)) value.forEach(walk);
    else if (value && typeof value === 'object') Object.entries(value).filter(([key]) => key === 'coordinates' || key === 'geometry' || key === 'features' || key === 'geometries').forEach(([,child]) => walk(child));
  };
  walk(data); return count ? bounds : null;
}
function escapeHtml(value) { const node=document.createElement('span'); node.textContent=value; return node.innerHTML; }

