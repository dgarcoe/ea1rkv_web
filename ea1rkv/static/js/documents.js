(() => {
  const assets = document.currentScript.dataset;
  const lang = document.documentElement.lang.split('-')[0];
  const [view, save, close, prev, next, minus, plus, loading, error] = ({
    gl: ['Visualizar','Descargar','Pechar','Anterior','Seguinte','Reducir','Ampliar','Cargando…','Non se puido abrir o PDF. Podes descargalo.'],
    en: ['View','Download','Close','Previous','Next','Zoom out','Zoom in','Loading…','Could not display this PDF. You can download it.']
  })[lang] || ['Visualizar','Descargar','Cerrar','Anterior','Siguiente','Reducir','Ampliar','Cargando…','No se pudo abrir el PDF. Puedes descargarlo.'];
  const dialog = document.querySelector('#doc-view');
  const find = selector => dialog.querySelector(selector);
  const sheet = find('.doc-sheet'), status = find('p'), download = find('a');
  const buttons = [...dialog.querySelectorAll('button')];
  buttons.forEach((b,i) => b.setAttribute('aria-label',[close,prev,next,minus,plus][i]));
  let task, pdf, page, zoom, generation = 0, privateUrl;
  async function load(source) {
    const lib = await import(assets.lib);
    lib.GlobalWorkerOptions.workerSrc = assets.worker;
    return lib.getDocument({ ...source, isEvalSupported:false, enableXfa:false });
  }
  async function paint(doc, number, width, ratio) {
    const p = await doc.getPage(number);
    const scale = width / p.getViewport({scale:1}).width;
    const viewport = p.getViewport({scale:scale * ratio});
    const canvas = document.createElement('canvas');
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    canvas.style.width = width + 'px';
    await p.render({canvasContext:canvas.getContext('2d'),viewport}).promise;
    return canvas;
  }
  async function render() {
    const id = ++generation;
    status.textContent = loading;
    find('output').textContent = page + ' / ' + pdf.numPages;
    buttons.slice(1).forEach((b,i) => b.disabled = [page<=1,page>=pdf.numPages,zoom<=.5,zoom>=3][i]);
    try {
      const canvas = await paint(pdf,page,(sheet.clientWidth-24)*zoom,Math.min(devicePixelRatio,1.5));
      if (id !== generation) return;
      find('canvas').replaceWith(canvas);
      status.textContent = '';
      sheet.scrollTo(0,0);
    } catch { if (id === generation) status.textContent = error; }
  }
  buttons[0].onclick = () => dialog.close();
  buttons.slice(1).forEach((b,i) => b.onclick = () => {
    page += [-1,1,0,0][i];
    zoom += [0,0,-.25,.25][i];
    render();
  });
  dialog.onclose = () => {
    generation++;
    task?.destroy();
    task = pdf = null;
    if (privateUrl) URL.revokeObjectURL(privateUrl);
    privateUrl = null;
    download.removeAttribute('href');
    find('canvas').replaceWith(document.createElement('canvas'));
  };
  async function open(title, url, blob) {
    const id = ++generation;
    find('strong').textContent = title;
    download.textContent = save;
    download.href = blob ? (privateUrl = URL.createObjectURL(blob)) : url;
    download.download = blob ? title + '.pdf' : '';
    buttons.slice(1).forEach(b => b.disabled = true);
    find('output').textContent = '';
    status.textContent = loading;
    dialog.showModal();
    try {
      const job = await load(blob ? {data:await blob.arrayBuffer()} : {url});
      if (id !== generation) return job.destroy();
      task = job;
      const doc = await job.promise;
      if (id !== generation) return;
      pdf = doc; page = zoom = 1;
      render();
    } catch { if (id === generation) status.textContent = error; }
  }
  const queue = [];
  let running = 0;
  async function thumbnail(el) {
    let job;
    try {
      job = await load({url:el.dataset.pdf, disableAutoFetch:true, disableStream:true});
      const doc = await job.promise;
      el.replaceChildren(await paint(doc,1,80,2));
    } catch { /* Keep the file icon and download link. */ }
    finally { job?.destroy(); running--; pump(); }
  }
  function pump() {
    while (running < 2 && queue.length) { running++; thumbnail(queue.shift()); }
  }
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) if (entry.isIntersecting) {
      observer.unobserve(entry.target);
      queue.push(entry.target);
    }
    pump();
  });
  function enhance(root) {
    root.querySelectorAll('a[data-document], [data-document-links] a[href*="/documents/"]').forEach(a => {
      if (a.closest('.doc-card') || a.origin !== location.origin) return;
      const rich = !a.hasAttribute('data-document');
      if (rich) {
        const block = a.closest('p,li,[data-document-links]');
        if (!block || !/^\/(?:es\/|gl\/|en\/)?documents\//.test(a.pathname)) return;
        // TinyMCE can wrap a link in bold/italic or leave a trailing break.
        const rest = block.cloneNode(true);
        rest.querySelector('a')?.remove();
        if (rest.textContent.replace(/[\s\u200b]/g, '') ||
            rest.querySelector('a,img,video,audio,iframe,table,.doc-card')) return;
      }
      const title = a.dataset.title || a.textContent.trim();
      const ext = (a.hasAttribute('data-private') ? '.' + a.dataset.name.replace(/^\./,'') : a.dataset.name || a.pathname).match(/\.([a-z0-9]{1,8})$/i)?.[1].toUpperCase() || 'FILE';
      const card = document.createElement('span');
      card.className = 'doc-card';
      card.innerHTML = '<span class="doc-cover" aria-hidden="true"></span><span><strong></strong><small></small><span class="doc-actions"></span></span>';
      const cover = card.firstChild, actions = card.querySelector('.doc-actions');
      cover.textContent = ext;
      if (rich) {
        const [heading, ...description] = title.split(' | ');
        card.querySelector('strong').textContent = heading;
        if (description.length) {
          const caption = document.createElement('span');
          caption.style.display = 'block';
          caption.textContent = description.join(' | ');
          card.querySelector('strong').after(caption);
        }
      }
      const size = Number(a.dataset.size);
      const meta = card.querySelector('small');
      function showSize(bytes) {
        meta.textContent = ext + (bytes > 0 ? ' · ' + (bytes >= 1048576 ? (bytes/1048576).toFixed(1)+' MB' : Math.ceil(bytes/1024)+' KB') : '');
      }
      showSize(size);
      if (rich) fetch(a.href,{method:'HEAD',redirect:'error'}).then(r => {
        if (r.ok && !r.headers.get('Content-Type')?.includes('text/html')) showSize(Number(r.headers.get('Content-Length')));
      }).catch(()=>{});
      a.replaceWith(card);
      if (ext === 'PDF') {
        if (a.hasAttribute('data-portal')) {
          const btn = document.createElement('button');
          btn.type = 'button'; btn.textContent = view;
          btn.onclick = async () => {
            btn.disabled = true;
            try {
              const res = await fetch(a.href, {cache:'no-store'});
              if (res.redirected) return location.assign(res.url);
              if (!res.ok || !res.headers.get('Content-Type')?.startsWith('application/pdf')) throw Error();
              await open(title, null, await res.blob());
            } catch { location.assign(a.href); }
            finally { btn.disabled = false; }
          };
          actions.append(btn);
        } else if (a.hasAttribute('data-private')) {
          const link = document.createElement('a');
          link.href = a.href + '?preview=1'; link.textContent = view;
          actions.append(link);
        } else {
          cover.dataset.pdf = a.href;
          observer.observe(cover);
          const btn = document.createElement('button');
          btn.type = 'button'; btn.textContent = view;
          btn.onclick = () => open(title,a.href);
          actions.append(btn);
        }
      }
      a.textContent = save;
      a.setAttribute('aria-label',save + ': ' + title);
      actions.append(a);
    });
  }
  enhance(document);
  const main = document.querySelector('main');
  if (main) new MutationObserver(records => {
    for (const record of records) for (const node of record.addedNodes)
      if (node.nodeType === 1 && !node.closest('.doc-card')) enhance(node);
  }).observe(main,{childList:true,subtree:true});
  const form = document.querySelector('form[data-private-pdf=".pdf"]');
  if (form && new URLSearchParams(location.search).get('preview') === '1') {
    const submit = form.querySelector('button[type=submit]');
    submit.textContent = view;
    form.addEventListener('submit',async e => {
      e.preventDefault();
      submit.disabled = true;
      try {
        const response = await fetch(form.action,{method:'POST',body:new FormData(form),cache:'no-store'});
        if (!response.ok || !response.headers.get('Content-Type')?.startsWith('application/pdf')) {
          if (response.redirected) location.assign(response.url);
          else if (response.headers.get('Content-Type')?.includes('text/html')) {
            const updated = new DOMParser().parseFromString(await response.text(),'text/html').querySelector('form[data-private-pdf]');
            if (!updated) throw Error();
            updated.querySelector('button[type=submit]').textContent = view;
            form.replaceChildren(...updated.childNodes);
          } else throw Error();
          return;
        }
        await open(form.dataset.title,null,await response.blob());
      } catch { location.assign(location.pathname); }
      finally { submit.disabled = false; }
    });
  }
})();
