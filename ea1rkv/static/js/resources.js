(() => {
  const root = document.getElementById('resources');
  const search = root.querySelector('input');
  const topics = root.querySelector('select');
  const sections = root.querySelectorAll('[data-section]');
  const buttons = [...root.querySelectorAll('[data-kind]')];
  const normalize = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  const items = [...root.querySelectorAll('[data-resource]')].map(el => ({
    el, kind: el.dataset.resource, tags: el.dataset.topics.split(' '),
    text: normalize(el.textContent + ' ' + [...el.querySelectorAll('a')].map(a => a.href).join(' '))
  }));
  let selected = '';
  function update() {
    const words = normalize(search.value).split(/\s+/);
    const counts = {'': 0};
    let total = 0;
    for (const item of items) {
      const match = (!topics.value || item.tags.includes(topics.value)) &&
        words.every(word => item.text.includes(word));
      if (match) {
        counts['']++;
        counts[item.kind] = (counts[item.kind] || 0) + 1;
      }
      item.el.hidden = !match || (!!selected && item.kind !== selected);
      if (!item.el.hidden) total++;
    }
    for (const section of sections) {
      const kind = section.dataset.section;
      const count = selected && selected !== kind ? 0 : counts[kind] || 0;
      section.hidden = count === 0;
      section.querySelector('[data-count]').textContent = count;
    }
    for (const button of buttons) {
      const active = selected === button.dataset.kind;
      button.setAttribute('aria-pressed', String(active));
      button.classList.toggle('active', active);
      button.querySelector('span').textContent = counts[button.dataset.kind] || 0;
    }
    root.querySelector('output').textContent = total;
    root.querySelector('[data-empty]').hidden = total !== 0;
  }
  buttons.forEach(button => button.onclick = () => { selected = button.dataset.kind; update(); });
  topics.onchange = search.oninput = update;
  root.querySelector('[data-reset]').onclick = () => {
    selected = topics.value = search.value = '';
    update();
  };
  update();
  root.querySelector('[data-filters]').hidden = false;
})();
