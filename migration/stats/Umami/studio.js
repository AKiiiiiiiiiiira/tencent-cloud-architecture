(() => {
  if (navigator.doNotTrack === '1' || navigator.globalPrivacyControl || window.top !== window.self) return;
  const pages = {'/':'home','/library/':'library','/moyu/':'moyu','/brief/':'brief','/studio-calendar/':'calendar'};
  const key = path => Object.hasOwn(pages,path) ? pages[path] : null;
  let current = key(location.pathname);
  if (!current) return;
  function send(action) {
    fetch('/_studio/collect/' + action, {method:'POST',credentials:'omit',referrerPolicy:'no-referrer',keepalive:true}).catch(()=>{});
  }
  send(current);
  const nav=document.querySelector('nav');
  if (current==='home' && nav) {
    new MutationObserver(() => {
      const active=nav.querySelector('[data-app][aria-pressed="true"]');
      if(!active) return;
      const to=active.dataset.app==='home'?'home':key(document.querySelector('#external')?.pathname);
      if(!to || to===current) return;
      send(current+'/open-'+to);
      current=to;
      send(current);
    }).observe(nav,{subtree:true,attributes:true,attributeFilter:['aria-pressed']});
  }
  document.addEventListener('click', e => {
    const link = e.target.closest?.('a[href]');
    if(!link || link.origin !== location.origin) return;
    const to = key(link.pathname);
    if (to && to !== current) send(current + '/open-' + to);
  },true);
})();