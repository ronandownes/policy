(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const board = document.querySelector('.board');
  const columns = [...board.querySelectorAll('[data-column]')];
  const keys = columns.map(column => column.dataset.column);
  const cards = new Map([...board.querySelectorAll('[data-id]')].map(card => [card.dataset.id, card]));
  const names = Object.fromEntries(columns.map(col => [col.dataset.column, get(col.getAttribute('aria-labelledby')).textContent.trim()]));
  const storageKey = 'well-connected-classroom-resources-v1';
  const arrange = get('arrange');
  const dialog = get('layout-dialog');
  const input = get('layout-value');
  const status = get('status');
  let editing = false;
  let dragged = null;

  function currentOrder() {
    return Object.fromEntries(columns.map(col => [col.dataset.column, [...col.children].map(card => card.dataset.id)]));
  }
  const original = currentOrder();
  let siteOrder = original;

  function readJSON(text) {
    try { return JSON.parse(text); } catch { return null; }
  }
  function validLayout(candidate) {
    return candidate && keys.every(key => Array.isArray(candidate[key]));
  }
  function normalise(candidate, fallback = original) {
    const result = Object.fromEntries(keys.map(key => [key, []]));
    const seen = new Set();
    for (const source of [candidate, fallback, original]) {
      if (!validLayout(source)) continue;
      for (const key of keys) {
        for (const id of source[key]) {
          if (!cards.has(id) || seen.has(id)) continue;
          result[key].push(id);
          seen.add(id);
        }
      }
    }
    return result;
  }
  function apply(layout) {
    for (const column of columns) {
      for (const id of layout[column.dataset.column]) column.append(cards.get(id));
    }
    updateControls();
  }
  function stored() {
    try { return readJSON(localStorage.getItem(storageKey)); } catch { return null; }
  }
  function changeAddress(value) {
    const url = new URL(location.href);
    if (value) url.searchParams.set('layout', JSON.stringify(value));
    else url.searchParams.delete('layout');
    return url;
  }
  function removeSharedParameter() {
    if (new URL(location.href).searchParams.has('layout')) history.replaceState(null, '', changeAddress(null));
  }
  function remember(message) {
    try {
      localStorage.setItem(storageKey, JSON.stringify(currentOrder()));
      status.textContent = message;
    } catch { status.textContent = message + ' Use Copy layout link to keep this arrangement.'; }
    removeSharedParameter();
    updateControls();
  }
  function title(card) { return card.querySelector('h3').textContent; }
  function otherColumn(card) { return columns.find(col => col !== card.parentElement); }
  function updateControls() {
    for (const card of cards.values()) {
      card.draggable = editing;
      for (const linkOrImage of card.querySelectorAll('a,img')) {
        if (editing) linkOrImage.draggable = false;
        else linkOrImage.removeAttribute('draggable');
      }
      const controls = card.querySelector('.card-controls');
      if (!controls) continue;
      controls.hidden = !editing;
      const [up, down, across] = controls.children;
      up.disabled = !card.previousElementSibling;
      down.disabled = !card.nextElementSibling;
      const destination = names[otherColumn(card).dataset.column];
      across.textContent = 'Move to ' + destination;
      across.setAttribute('aria-label', 'Move ' + title(card) + ' to ' + destination);
    }
  }
  function moved(card) {
    const col = card.parentElement;
    const index = [...col.children].indexOf(card) + 1;
    remember(`${title(card)} moved to ${names[col.dataset.column]}, position ${index} of ${col.children.length}.`);
  }
  for (const card of cards.values()) {
    const controls = document.createElement('div');
    controls.className = 'card-controls';
    controls.hidden = true;
    for (const [action, label] of [['up','Move up'],['down','Move down'],['across','Move to other section']]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      button.setAttribute('aria-label', label + ' — ' + title(card));
      button.addEventListener('click', () => {
        if (action === 'up' && card.previousElementSibling) card.previousElementSibling.before(card);
        else if (action === 'down' && card.nextElementSibling) card.nextElementSibling.after(card);
        else if (action === 'across') otherColumn(card).append(card);
        moved(card);
        (button.disabled ? controls.querySelector('button:not(:disabled)') : button).focus();
      });
      controls.append(button);
    }
    card.append(controls);
    card.addEventListener('dragstart', event => {
      if (!editing || !event.dataTransfer || event.target !== card) { event.preventDefault(); return; }
      dragged = card;
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', card.dataset.id);
      card.classList.add('dragging');
    });
  }
  function clearMarkers() {
    board.querySelectorAll('.over,.before,.after').forEach(el => el.classList.remove('over','before','after'));
  }
  function endDrag() {
    clearMarkers();
    if (dragged) dragged.classList.remove('dragging');
    dragged = null;
  }
  function destination(col, y) {
    return [...col.children].filter(card => card !== dragged).find(card => {
      const rect = card.getBoundingClientRect();
      return y < rect.top + rect.height / 2;
    }) || null;
  }
  for (const col of columns) {
    const section = col.closest('section');
    section.addEventListener('dragover', event => {
      if (!editing || !dragged) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      clearMarkers();
      col.classList.add('over');
      const next = destination(col, event.clientY);
      if (next) next.classList.add('before');
      else if (col.lastElementChild !== dragged) col.lastElementChild?.classList.add('after');
    });
    section.addEventListener('dragleave', event => { if (!section.contains(event.relatedTarget)) clearMarkers(); });
    section.addEventListener('drop', event => {
      if (!editing || !dragged) return;
      event.preventDefault();
      const card = dragged;
      col.insertBefore(card, destination(col, event.clientY));
      endDrag();
      moved(card);
    });
  }
  board.addEventListener('dragend', endDrag);
  arrange.addEventListener('click', () => {
    editing = !editing;
    document.body.classList.toggle('arranging', editing);
    arrange.setAttribute('aria-pressed', String(editing));
    arrange.textContent = editing ? 'Done' : 'Arrange cards';
    get('options').hidden = !editing;
    updateControls();
  });
  get('reset').addEventListener('click', () => {
    try { localStorage.removeItem(storageKey); } catch { /* The site order also works without storage. */ }
    removeSharedParameter();
    apply(siteOrder);
    status.textContent = 'Site order restored.';
  });
  function showLayout(publish) {
    const order = currentOrder();
    get('dialog-title').textContent = publish ? 'Publish this order' : 'Share this layout';
    get('dialog-help').textContent = publish
      ? 'As the site owner, copy the order and open the GitHub editor. Replace the contents of layout.json and commit the change to make this the site order.'
      : 'Open this link on another device or send it to someone to show the cards in this order.';
    input.value = publish ? JSON.stringify(order, null, 2) + '\n' : changeAddress(order).href;
    get('edit-layout').hidden = !publish;
    get('copy-feedback').textContent = '';
    dialog.showModal();
    input.select();
  }
  async function copyValue() {
    try {
      await navigator.clipboard.writeText(input.value);
      get('copy-feedback').textContent = 'Copied.';
    } catch {
      input.focus(); input.select();
      get('copy-feedback').textContent = 'The text is selected. Use your device’s Copy command.';
    }
  }
  get('share').addEventListener('click', () => { showLayout(false); copyValue(); });
  get('publish').addEventListener('click', () => showLayout(true));
  get('copy-value').addEventListener('click', copyValue);

  async function start() {
    try {
      const response = await fetch('layout.json', {cache:'no-cache'});
      if (response.ok) siteOrder = normalise(await response.json());
    } catch { /* All resource links and the original order are already in the HTML. */ }
    const shared = readJSON(new URL(location.href).searchParams.get('layout'));
    const chosen = validLayout(shared) ? shared : stored();
    apply(normalise(chosen, siteOrder));
    arrange.hidden = false;
  }
  start();
})();
