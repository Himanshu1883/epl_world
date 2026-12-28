(() => {
  'use strict';
  const form = document.getElementById('menu-editor');
  const $ = selector => form.querySelector(selector);
  const get = id => JSON.parse(document.getElementById(id).textContent);
  const catalog = get('menu-catalog');
  const fields = {footer_heading:'Headline',footer_description:'Description',cta_label:'Button',footer_note:'Travel note',copyright:'Copyright'};
  const types = {
    header:{football:'Football',artists:'Concerts',sports:'Sports',other:'Other tickets',link:'Direct link',custom:'Custom dropdown'},
    actions:{sell:'Primary',track:'Track order',link:'Plain link',help:'Mobile help'},
    footer:{column:'Column',strip:'Link strip'}
  };
  const icons = {
    grip:'M9 5h.1M15 5h.1M9 12h.1M15 12h.1M9 19h.1M15 19h.1',
    up:'M6 11l6-6 6 6M12 5v14', down:'M6 13l6 6 6-6M12 19V5',
    edit:'M4 16 16 4a2.8 2.8 0 0 1 4 4L8 20l-5 1zM14 6l4 4',
    hide:'M2 12Q12 -4 22 12Q12 28 2 12zM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    show:'M3 3l18 18M3 12q2-3 4-4M10 5q6-1 12 7l-3 4M15 19q-7 2-13-7',
    remove:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7'
  };
  const icon = key => '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[key]+'"'+(key==='grip'?' style="stroke-width:3"':'')+' /></svg>';
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const status = (text,state='') => {
    $('.me-status').textContent=text;
    $('.me-status').dataset.state=state;
  };
  let doc=get('menu-layout');
  doc.branches??={};
  const heading={header:'Navbar',actions:'Action buttons',footer:'Footer',copy:'Footer text & button'};
  const sets={football:['competitions'],sports:['sports'],artists:['artists','concerts'],other:['cities','venues','other','discover']};
  const relations=catalog.relations;
  const saved=()=>JSON.stringify(doc);
  let baseline=saved(), lang='en', dirty=false, busy=false, drag=null;
  const history=[], open=new Set();
  let stack=[],current,key;
  const rows=()=>current.rows;
  const text=row=>(lang==='ar'?row.ar:row.title)||row.title||row.ref||'…';
  const shown=row=>row.visible!==false;
  function visible(node){
    const rows=node.rows.filter(shown);
    if(node.group===doc.groups.cities||node.group===doc.groups.venues)return rows.slice(0,8);
    if(node.group===doc.groups.other)return rows.slice(0,3);
    return rows;
  }
  const source=(key,list,label,owner)=>({key,rows:list,label,owner});
  const root=key=>source(key,key==='copy'?Object.values(doc.copy):doc[key],heading[key]);
  // Materialize one branch at a time. Only the changed order or label overrides are stored.
  function live(id,label,base,group=null) {
    const rules=group?group.items:doc.branches[id]||[];
    const rest=new Map(base.map(row=>[row.ref,row])),items=[];
    for(const rule of rules){
      if(!rule.ref){items.push({...rule});continue;}
      const match=rest.get(rule.ref);
      if(match){items.push({...match,...rule});rest.delete(rule.ref);}
    }
    for(const row of rest.values())items.push({...row});
    return {key:'live',id,label,base,rows:items,group};
  }
  function sync() {
    if(key==='folders')rows().forEach((row,i)=>{row.position=i;});
    const {id,base,group}=current;
    if(!base)return;
    const originals=new Map(base.map(row=>[row.ref,row]));
    const items=rows().map(item=>{
      if(!item.ref)return item;
      const original=originals.get(item.ref), rule={ref:item.ref};
      if(!shown(item))rule.visible=false;
      if(item.title!==original.title||item.ar!==original.ar){rule.title=item.title;rule.ar=item.ar;}
      if(item.href!==original.href)rule.href=item.href;
      return rule;
    });
    // Unpinned rows are appended in catalogue order. Keep the untouched suffix live.
    const order=new Map(base.map((row,i)=>[row.ref,i]));
    let end=base.length;
    while(items.length){
      const rule=items.at(-1), index=order.get(rule.ref);
      if(index===undefined || index>=end || Object.keys(rule).length!==1)break;
      items.pop();
      end=index;
    }
    if(group)group.items=items;
    else if(!items.length)delete doc.branches[id];
    else doc.branches[id]=items;
  }
  const dates=ids=>(ids||[]).map(id=>catalog.events[id]).filter(Boolean);
  const pick=(values,allowed=[])=>values.filter(row=>allowed.includes(row.ref));
  function child(node,row) {
    if(node.key==='header'&&sets[row.kind]){
      const groups=sets[row.kind].map(k=>doc.groups[k]).sort((a,b)=>(a.position??99)-(b.position??99));
      return {...source('folders',groups,row.title),panel:row.kind};
    }
    if(node.key==='folders'){
      const name=sets[node.panel].find(k=>doc.groups[k]===row);
      if(name==='discover')return source('links',row.items,row.title,row);
      const base=name==='competitions'?pick(catalog.competitions,catalog.football):catalog[name];
      return live(node.panel,row.title,base,row);
    }
    if(node.key==='footer'||(node.key==='header'&&row.kind==='custom'))return source('links',row.items,row.title,row);
    if(!node.id||!row.ref)return;
    const id=node.id+'|'+row.ref;
    if(node.id==='football') {
      const clubs=pick(catalog.clubs,relations.competitions[row.ref]);
      return clubs.length ? live(id,row.title,clubs) : live(id+'|events',row.title,dates(relations.competition_events[row.ref]));
    }
    if(node.id==='sports')return live(id,row.title,pick(catalog.competitions,relations.sport_competitions[row.ref]));
    if(node.id.startsWith('sports|')&&row.ref.startsWith('competitions/'))
      return live(id,row.title,dates(relations.competition_events[row.ref]));
    if(node.id.startsWith('football|')&&row.ref.startsWith('clubs/')){
      const ids=new Set(relations.competition_events[node.id.split('|')[1]]);
      return live(id,row.title,dates((relations.club_events[row.ref]||[]).filter(pk=>ids.has(pk))));
    }
  }
  function visit(path) {
    stack=path;current=stack.at(-1);key=current.key;
    open.clear();$('#me-search input').value='';
    render();
    const box=$('.me-main');
    if(box.getBoundingClientRect().top<0)box.scrollIntoView({block:'start'});
  }
  function go(path,row) {
    collapsePreview();
    const node=path.at(-1), next=child(node,row);
    if(next)visit([...path,{...next,via:row}]);
    else {
      visit(path);open.add(row);drawList();
      $('#me-items [data-open]')?.scrollIntoView({block:'nearest'});
    }
  }
  function remember() {
    history.push({json:saved(),path:stack.map((page,i)=>i===0||!page.via?page.key:stack[i-1].rows.indexOf(page.via))});
    if(history.length>30)history.shift();
  }
  function change() {
    dirty=baseline!==saved();
    $('.me-apply').disabled=!dirty||busy;
    $('[data-action=undo]').disabled=!history.length||busy;
    $('[data-action=reset]').disabled=!dirty||busy;
    status(dirty?'Unsaved changes':'No pending changes',dirty?'dirty':'');
    preview();
  }
  function preview(){
    const sample=$('.me-sample');
    sample.replaceChildren();
    sample.lang=lang;sample.dir=lang==='ar'?'rtl':'ltr';
    const brand=el('span','me-brand',sample.dataset.brand);
    if(sample.dataset.logo){
      const img=el('img');img.alt=sample.dataset.brand;img.src=sample.dataset.logo;
      img.onerror=()=>img.remove();brand.prepend(img);
    }
    function jump(label,fn,cls=''){
      const b=el('button',cls,label);b.type='button';b.onclick=fn;return b;
    }
    if(stack[0].key==='footer'){
      const panel=el('div','me-footer'),hero=el('div','me-foot-hero'),intro=el('div');
      intro.append(brand);
      const copy=(field,cls)=>shown(doc.copy[field])?jump(text(doc.copy[field]),()=>go([stack[0],root('copy')],doc.copy[field]),cls):'';
      intro.append(copy('footer_heading','me-tagline'),copy('footer_description',''));
      hero.append(intro,copy('cta_label','me-yellow'));panel.append(hero);
      const columns=el('div','me-columns');
      let previous;
      for(const group of visible(stack[0])){
        if(!group.items.some(shown))continue;
        const block=el('section',group.kind==='strip'?'me-strip':'');
        const node={...child(stack[0],group),via:group};
        block.append(jump(text(group),()=>go([stack[0]],group),stack[1]?.via===group?'me-active':''));
        for(const row of visible(node))block.append(jump(text(row),()=>go([stack[0],node],row)));
        if(previous==='footer_legal' && group.source==='footer_support')columns.lastElementChild.append(block);
        else columns.append(block);
        previous=group.source;
      }
      const bottom=el('div','me-footnote');
      const copyright=copy('copyright','');
      if(copyright)copyright.prepend('© '+new Date().getUTCFullYear()+' '+sample.dataset.brand+' · ');
      bottom.append(copyright,copy('footer_note',''));
      panel.append(columns,bottom);sample.append(panel);return;
    }
    const nav=el('div','me-navbar'),links=el('div','me-tabs');
    const active=stack[1]?.via || visible(stack[0]).find(row=>child(stack[0],row));
    for(const row of visible(stack[0])){
      const tab=jump(text(row),()=>go([stack[0]],row),row===active?'me-active':'');
      if(child(stack[0],row))tab.append(el('span','me-chevron'));
      links.append(tab);
    }
    nav.append(brand,links);
    const utility=el('div','me-utility');
    for(const item of doc.actions.filter(row=>shown(row)&&row.kind!=='help'))utility.append(jump(text(item),()=>go([stack[0],root('actions')],item),item.kind==='sell'?'me-sell':''));
    utility.append(el('span','',lang.toUpperCase()+'  ·  GBP'));
    nav.append(utility);sample.append(nav);
    if(!active||!shown(active)||!child(stack[0],active)){
      sample.append(el('p','me-empty',lang==='ar'?'رابط مباشر أو مخفي':'Direct link or hidden item'));return;
    }
    const panel=el('div','me-panel');
    const folder=stack[1]?.via===active?stack[1]:{...child(stack[0],active),via:active};
    const base=[stack[0],folder];
    const pathTo=(path,row)=>{
      const next=stack[path.length]?.via===row?stack[path.length]:{...child(path.at(-1),row),via:row};
      return [...path,next];
    };
    function column(path,title,selected,block=el('section')) {
      const node=path.at(-1),list=el('div','me-options');
      const heading=jump(title,()=>visit(path),'me-col-title');
      block.append(heading);
      const ar=lang==='ar',all=ar?'عرض الكل ←':'View all →';
      const isClub=node.via?.ref?.startsWith('clubs/');
      if(isClub||node.via?.ref?.startsWith('competitions/')){
        const label=isClub?(ar?'جميع فعاليات النادي':'All club events'):(ar?'جميع فعاليات البطولة':'All competition events');
        block.append(jump(label+(ar?' ←':' →'),()=>visit(path),'me-all'));
      }
      for(const item of visible(node)){
        const link=jump(text(item),()=>go(path,item),item.ref&&item.ref===selected?.ref?'me-current':'');
        if(item.image && /^(https?:\/\/|\/[^/])/.test(item.image)){
          const img=el('img');img.alt='';img.loading='lazy';img.src=item.image;
          img.onerror=()=>img.remove();
          link.classList.add('me-art');link.prepend(img);
        }
        if(item.date){
          const day=Number.isNaN(Date.parse(item.date)) ? (ar?'سيُحدّد التاريخ لاحقًا':'Date to be confirmed') :
            new Date(item.date).toLocaleDateString(ar?'ar':'en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
          if(node.group)link.append(' · '+day);
          else link.append(el('small','',[day,ar?item.venueAr:item.venue].filter(Boolean).join(' · ')));
        }
        if(item.ref&&/^(clubs|competitions|sports)\//.test(item.ref))link.classList.add('me-arrow');
        list.append(link);
      }
      if(!list.childNodes.length)list.append(el('p','me-empty',lang==='ar'?'لا توجد روابط':'No visible links'));
      block.append(list);
      if(['football','sports'].includes(node.id)){
        block.append(jump(all,()=>visit(path),'me-all'));
        if(node.id==='football')block.append(jump(ar?'جميع البطولات ←':'View all competitions →',()=>visit(path),'me-all'));
      }else if([doc.groups.artists,doc.groups.venues,doc.groups.cities].includes(node.group)){
        block.append(jump(ar?all:'Browse all '+title.toLowerCase()+' →',()=>visit(path),'me-all'));
      }
      return block;
    }
    if(['football','sports'].includes(folder.panel)){
      const group=folder.rows[0];
      if(shown(group)){
        let path=pathTo(base,group),title=text(group);
        for(let i=0;i<3;i++){
          const node=path.at(-1),choices=visible(node);
          const selected=choices.find(r=>r.ref&&r.ref===stack[path.length]?.via?.ref)||choices.find(r=>child(node,r));
          panel.append(column(path,title,selected));
          if(!selected||!child(node,selected))break;
          title=text(selected);path=pathTo(path,selected);
        }
      }
    }else if(folder.key==='folders'){
      const title=el('div','me-panel-title'),intro=el('div');
      intro.append(el('small','',lang==='ar'?'استكشف':'Explore'),text(active));title.append(intro);
      title.append(jump(lang==='ar'?'عرض الكل ←':'View all →',()=>visit(base),'me-all'));panel.append(title);
      let block;
      const paths=visible(folder).map(group=>pathTo(base,group)).filter(path=>visible(path.at(-1)).length);
      paths.forEach((path,index)=>{
        if(index<3)block=el('section');
        panel.append(column(path,text(path.at(-1).via),null,block));
      });
    }else panel.append(column(base,text(active)));
    if(!panel.childNodes.length)panel.append(el('p','me-empty',lang==='ar'?'لا توجد روابط':'No visible links'));
    sample.append(panel);
    panel.querySelectorAll('.me-current').forEach(row=>{const list=row.parentElement;if(row.offsetTop>list.clientHeight)list.scrollTop=row.offsetTop-50;});
  }
  function button(action,label,fn,disabled=false) {
    const b=el('button');
    b.type='button'; b.title=label; b.dataset.action=action; b.disabled=disabled;
    b.setAttribute('aria-label',label);
    if (icons[action]) b.innerHTML=icon(action); else b.textContent=label;
    b.onclick=fn;
    return b;
  }
  function commit(fn) {
    remember(); fn(); sync(); change(); render();
  }
  const manual = parent => {if(parent?.source) parent.source='';};
  function pair(row, specs, parent, large=false) {
    const box=el('div','me-pair');
    for (const [name,caption,options] of specs) {
      const wrap=el('label','',caption);
      const input=el(options?'select':large?'textarea':'input');
      if (options) for (const [value,title] of Object.entries(options)) input.add(new Option(title,value));
      else {
        input.maxLength=name==='href'?1024:large?500:255;
        if(name==='ar'){input.dir='rtl';input.lang='ar';}
        if(name==='href')input.placeholder='/en/… or https://…';
      }
      input.value=row[name]||'';
      let initial=true;
      input.onfocus=()=>{initial=true;};
      input.oninput=()=>{
        if(initial){remember();initial=false;}
        manual(parent);
        row[name]=input.value;
        if(name==='kind' && row.kind==='custom') row.items??=[];
        sync();change();
        const box=input.closest('.me-item');
        if(box) describe(box.querySelector('.me-summary'),row,key);
      };
      if(options)input.onchange=render;
      wrap.append(input);box.append(wrap);
    }
    return box;
  }
  const labels=[['title','English'],['ar','Arabic · العربية']];
  function describe(b,row,kind) {
    const name=el('span'), arabic=el('span');
    name.append(el('bdi','',row.title||row.ref||'Untitled'));
    if(kind==='copy') name.prepend(el('small','',fields[Object.keys(doc.copy).find(k=>doc.copy[k]===row)]));
    else if (row.href) name.append(el('small','',[row.date,row.href].filter(Boolean).join(' · ')));
    arabic.lang='ar';arabic.dir='rtl';arabic.append(el('bdi','',row.ar||'—'));
    b.replaceChildren(name,arabic);
    const tag=types[kind]?.[row.kind] || (row.ref?'Live':'');
    if(tag) b.append(el('em','',tag));
  }
  function insert(list,parent) {
    const row={title:'',ar:'',visible:true,href:''};
    if(key==='footer'){row.kind='column';row.items=[];}
    if(!parent && (key==='header'||key==='actions')) row.kind='link';
    $('#me-search input').value='';
    commit(()=>{manual(parent);list.push(row);open.add(row);});
    const field=$('#me-items [data-new] input');
    field?.scrollIntoView({block:'center'});
    field?.focus({preventScroll:true});
  }
  function line(row,index,list,parent) {
    const kind=key;
    const next=child(current,row);
    const box=el('div','me-item'), bar=el('div','me-row'), ops=el('div','me-ops');
    const expanded=open.has(row), isShown=row.visible!==false;
    if(!isShown)box.dataset.dim='';
    if(expanded)box.dataset.open='';
    if(!row.title&&!row.ref)box.dataset.new='';
    function move(to) {
      if(to===index)return;
      commit(()=>{manual(parent);list.splice(index,1);list.splice(to,0,row);});
      const target=[...$('#me-items').querySelectorAll('.me-row')].find(node=>node.record===row);
      target?.querySelector('.me-summary')?.focus({preventScroll:true});
      target?.scrollIntoView({block:'nearest'});
    }
    bar.record=row;
    if(kind!=='copy' && (kind!=='folders'||list.length>1)){
      const grip=el('span','me-grip');grip.innerHTML=icon('grip');grip.title='Drag to reorder';
      grip.draggable=true;
      grip.ondragstart=e=>{drag={list,index};e.dataTransfer.setData('text/plain',String(index));};
      grip.ondragend=()=>{drag=null;};
      bar.ondragover=e=>{if(drag?.list===list){e.preventDefault();bar.dataset.over='';}};
      bar.ondragleave=()=>delete bar.dataset.over;
      bar.ondrop=e=>{
        if(drag?.list!==list)return;
        e.preventDefault();delete bar.dataset.over;
        const from=drag.index;drag=null;
        commit(()=>{manual(parent);list.splice(index,0,...list.splice(from,1));});
      };
      bar.append(grip);
      ops.append(button('up','Move up',()=>move(index-1),index===0),button('down','Move down',()=>move(index+1),index===list.length-1));
    }
    function toggle() {
      if(expanded)open.delete(row);else open.add(row);
      const replacement=line(row,index,list,parent);
      box.replaceWith(replacement);
      replacement.querySelector('.me-summary').focus({preventScroll:true});
    }
    const summary=button('summary',(next?'Open ':'Edit ')+(row.title||'link'),next?()=>go(stack,row):toggle);
    summary.removeAttribute('aria-label');
    summary.className='me-summary';
    if(!next)summary.setAttribute('aria-expanded',String(expanded));
    describe(summary,row,kind);
    ops.append(button('edit',expanded?'Close editor':'Edit',toggle));
    ops.append(button(isShown?'hide':'show',isShown?'Hide':'Show',()=>commit(()=>{manual(parent);row.visible=!isShown;})));
    if(!['copy','folders'].includes(kind)&&!row.ref)ops.append(button('remove','Remove',()=>commit(()=>{manual(parent);list.splice(index,1);})));
    bar.append(summary,ops);
    if(next){
      const drill=button('children','Open '+row.title,()=>go(stack,row));
      drill.textContent=visible(next).length+'  ›';
      bar.append(drill);
    }
    box.append(bar);
    if(!expanded)return box;
    const body=el('div','me-fields');
    body.append(pair(row,labels,parent,kind==='copy'));
    const specs=[];
    if(!['footer','folders'].includes(kind) && (kind!=='copy'||row===doc.copy.cta_label))specs.push(['href','Destination']);
    if(types[kind]) specs.push(['kind','Display',types[kind]]);
    if(specs.length)body.append(pair(row,specs,parent));
    if(next)body.append(button('children','Manage links →',()=>go(stack,row)));
    box.append(body);
    return box;
  }
  function drawList(){
    const list=rows(), root=$('#me-items');
    const q=$('#me-search input').value.trim().toLowerCase();
    root.replaceChildren();
    list.forEach((row,index)=>{
      if(!q||[row.title,row.ar,row.href].join(' ').toLowerCase().includes(q))root.append(line(row,index,list,current.owner));
    });
    if(!root.childNodes.length)root.append(el('p','me-empty',q?'No matching links.':'No links yet. Add one above.'));
  }
  function render() {
    const top=stack[0].key;
    for(const name of ['header','footer'])$('[data-action='+name+']').setAttribute('aria-pressed',String(name===top));
    const trail=$('.me-trail');
    trail.replaceChildren();
    stack.forEach((node,i)=>{
      if(i)trail.append(el('span','','›'));
      const item=button('crumb',node.via?.title||node.label,()=>visit(stack.slice(0,i+1)));
      if(node===current)item.setAttribute('aria-current','page');
      trail.append(item);
    });
    $('#me-title').textContent=current.label;
    $('#me-info').textContent=({header:'Open a menu to edit its dropdown. Drag rows or use the arrows to reorder.',
      folders:rows().length>1?'Reorder groups or open one to edit its links.':'Open this group to edit its links.',
      actions:'Primary and plain links appear on desktop and mobile. Help appears in the mobile menu.',
      footer:'Open a group to edit its links. Move groups to change the footer layout.',
      copy:'Edit both languages. The year updates automatically.',
      links:current.owner?.source?'Editing a link converts this group to a custom list.':'Edit the links in this group.'
    })[key]||'Changes apply to this menu only. New catalogue entries appear automatically.';
    if(current.id?.startsWith('football|') && !current.id.includes('|clubs/') && !current.id.endsWith('|events'))
      $('#me-info').textContent='Open a club for its fixtures. Reordering here only affects this competition.';
    if(current.group===doc.groups.other)$('#me-info').textContent='The first 3 visible events appear in the menu.';
    if(current.group===doc.groups.cities||current.group===doc.groups.venues)$('#me-info').textContent='The first 8 visible links appear in the menu.';
    const add=$('[data-action=add]');
    add.hidden=['copy','folders'].includes(key); add.textContent=key==='footer'?'+ Add group':'+ Add link';
    const extra=$('#me-extra');extra.replaceChildren();
    if(key==='header'||key==='footer'){
      const sub=key==='header'?'actions':'copy';
      extra.append(button('nested',heading[sub]+'   ›',()=>visit([stack[0],root(sub)])));
    }
    $('#me-search').hidden=rows().length<8 && !$('#me-search input').value;
    drawList();preview();
  }
  $('#me-search input').oninput=drawList;
  const previewToggle=$('[data-action=preview]');
  function collapsePreview(){
    previewToggle.setAttribute('aria-expanded','false');
    previewToggle.textContent='Preview';
  }
  previewToggle.onclick=()=>{
    const show=previewToggle.getAttribute('aria-expanded')==='false';
    previewToggle.setAttribute('aria-expanded',String(show));
    previewToggle.textContent=show?'Close preview':'Preview';
    $(show?'.me-preview':'.me-main').scrollIntoView({block:'start'});
  };
  $('[data-action=add]').onclick=()=>insert(rows(),current.owner);
  for(const code of ['en','ar']) $('[data-action='+code+']').onclick=()=>{
    lang=code;
    for(const b of form.querySelectorAll('.me-preview-bar button'))b.setAttribute('aria-pressed',String(b.dataset.action===lang));
    preview();
  };
  function restore({json,path}){
    doc=JSON.parse(json);
    const result=[root(path[0])];
    for(const index of path.slice(1)){
      if(typeof index==='string'){result.push(root(index));continue;}
      const last=result.at(-1),row=last.rows[index];
      if(!row||!child(last,row))break;
      result.push({...child(last,row),via:row});
    }
    visit(result);change();
  }
  $('[data-action=undo]').onclick=()=>restore(history.pop());
  $('[data-action=reset]').onclick=()=>{remember();restore({json:baseline,path:[stack[0].key]});};
  for(const code of ['header','footer'])$('[data-action='+code+']').onclick=()=>visit([root(code)]);
  window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault(); e.returnValue='';}});
  form.addEventListener('keydown',event=>{
    if(event.key==='Enter' && event.target.tagName==='INPUT')event.preventDefault();
  });
  form.onsubmit=async event=>{
    event.preventDefault();
    if(busy||!dirty)return;
    const data=new FormData(form), pending=JSON.stringify(doc);
    data.set('layout',pending);data.set('version',form.dataset.version);
    busy=true;change();status('Saving…');
    try {
      const response=await fetch(location.pathname,{method:'POST',body:data});
      if(response.redirected)throw new Error('Session expired. Sign in again before saving.');
      const result=await response.json();
      if(!response.ok||!result.saved)throw new Error(result.error||'Save failed. Please retry.');
      form.dataset.version=result.version;
      baseline=pending;history.length=0;busy=false;change();
      if(!dirty)status('Saved in English and Arabic');
    }catch(error){busy=false;change();status(error.message,'error');}
  };
  visit([root(location.hash==='#footer'?'footer':'header')]);
})();
