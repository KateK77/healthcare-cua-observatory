'use strict';
const $ = (s, root = document) => root.querySelector(s);
const escapeHTML = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const projectSearch = $('#project-search');
if (projectSearch) {
  const cards = [...document.querySelectorAll('.project-card')];
  const links = [...document.querySelectorAll('[data-workflow]')];
  const filterLinks = [...document.querySelectorAll('.workflow-filters [data-workflow]')];
  const validWorkflows = new Set(filterLinks.map(link => link.dataset.workflow));
  let activeWorkflow = new URLSearchParams(location.search).get('workflow') || '';
  if (!validWorkflows.has(activeWorkflow)) activeWorkflow = '';
  const reset = $('#reset-projects');
  function applyFilters() {
    const query = projectSearch.value.trim().toLowerCase();
    let count = 0;
    cards.forEach(card => {
      const matchesWorkflow = !activeWorkflow || card.dataset.workflows.split(' ').includes(activeWorkflow);
      card.hidden = !matchesWorkflow || !card.dataset.search.includes(query);
      if (!card.hidden) count++;
    });
    const selected = filterLinks.find(link => link.dataset.workflow === activeWorkflow);
    $('#project-count').textContent = `${count} of ${cards.length} environments${activeWorkflow ? ' · ' + selected.dataset.label : ''}`;
    $('#project-empty').hidden = count !== 0;
    reset.hidden = !query && !activeWorkflow;
    filterLinks.forEach(link => {
      if (link.dataset.workflow === activeWorkflow) link.setAttribute('aria-current', 'true');
      else link.removeAttribute('aria-current');
    });
  }
  function updateURL(push = false) {
    const url = new URL(location.href);
    for (const [key,value] of [['workflow',activeWorkflow],['q',projectSearch.value.trim()]]) {
      if (value) url.searchParams.set(key,value); else url.searchParams.delete(key);
    }
    url.hash = 'environments';
    history[push ? 'pushState' : 'replaceState'](null, '', url);
  }
  links.forEach(link => link.addEventListener('click', event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    activeWorkflow = link.dataset.workflow;
    // Each workflow opens its complete collection, even after a previous search.
    projectSearch.value = '';
    applyFilters();
    updateURL(true);
    $('#collection-title').focus({preventScroll:true});
    $('#environments').scrollIntoView({block:'start'});
  }));
  projectSearch.addEventListener('input', () => {applyFilters();updateURL();});
  reset.addEventListener('click', () => {
    projectSearch.value = '';activeWorkflow = '';applyFilters();updateURL(true);projectSearch.focus();
  });
  window.addEventListener('popstate', () => {
    const params = new URLSearchParams(location.search);
    activeWorkflow = params.get('workflow') || '';
    if (!validWorkflows.has(activeWorkflow)) activeWorkflow = '';
    projectSearch.value = params.get('q') || '';
    applyFilters();
  });
  applyFilters();
}
const explorer = $('[data-project]');
if (explorer) {
  const slug = explorer.dataset.project;
  const filters = $('#test-filters');
  const params = new URLSearchParams(location.search);
  for (const key of ['q','status','difficulty','module']) {
    if (params.has(key)) filters.elements[key].value = params.get(key);
  }
  let page = Math.max(1, parseInt(params.get('page') || '1', 10) || 1);
  let currentTests = new Map();
  let requestId = 0;
  let timer;
  let opener;
  const dialog = $('#test-dialog');
  function renderValue(value) {
    if (Array.isArray(value)) return '<ul>' + value.map(v => `<li>${renderInline(v)}</li>`).join('') + '</ul>';
    return `<p>${renderInline(value || 'Not recorded in this source.')}</p>`;
  }
  function renderInline(value) {
    if (value && typeof value === 'object') return escapeHTML(value.action || value.expected || JSON.stringify(value, null, 2));
    return escapeHTML(value);
  }
  function openCase(id, element) {
    const t = currentTests.get(id);
    if (!t) return;
    opener = element;
    $('#dialog-id').textContent = t.id;
    const sections = [['Preconditions',t.preconditions],['Task steps',t.steps],['Expected outcome',t.expected],['Acceptance criteria',t.criteria],['Recorded observation',t.observed],['Reason / blocker',t.reason],['Evidence limitations',t.limitations]].filter(([name,v]) => v || ['Recorded observation','Expected outcome'].includes(name));
    $('#dialog-content').innerHTML = `<h2 id="dialog-title">${escapeHTML(t.title)}</h2><p class="detail-meta">${escapeHTML(t.status)} · ${escapeHTML(t.difficulty)} · ${escapeHTML(t.module)}${t.optional ? ' · OPTIONAL' : ''}</p>` + sections.map(([label,v]) => `<section class="detail-section"><h3>${label}</h3>${renderValue(v)}</section>`).join('') + `<div class="detail-sources"><a href="${escapeHTML(t.definition_source)}" target="_blank" rel="noopener">Original definition ↗</a><a href="${escapeHTML(t.result_source)}" target="_blank" rel="noopener">Original result & evidence references ↗</a></div>`;
    dialog.showModal();
    $('#close-dialog').focus();
  }
  $('#close-dialog').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => opener?.focus());
  dialog.addEventListener('click', e => { if (e.target === dialog) {const r=dialog.getBoundingClientRect(); if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom) dialog.close();} });
  $('#test-rows').addEventListener('click', event => {
    const button = event.target.closest('[data-test]');
    if (button) openCase(button.dataset.test, button);
  });
  async function loadTests() {
    const sequence = ++requestId;
    const query = new URLSearchParams(new FormData(filters));
    for (const [k,v] of [...query]) if (!v) query.delete(k);
    query.set('page',page);
    $('#test-count').textContent = 'Loading tests…';
    $('#test-error').hidden = true;
    $('#test-empty').hidden = true;
    $('#previous-page').disabled = true;
    $('#next-page').disabled = true;
    try {
      const response = await fetch(`/api/tests/${encodeURIComponent(slug)}?${query}`);
      if (!response.ok) throw new Error('Unavailable');
      const data = await response.json();
      if (sequence !== requestId) return;
      page = data.page;
      query.set('page', page);
      history.replaceState(null,'',`${location.pathname}?${query}#tests`);
      currentTests = new Map(data.tests.map(t => [t.id,t]));
      $('#test-rows').innerHTML = data.tests.map(t => `<tr><td>${escapeHTML(t.id)}</td><td><button class="row-link" data-test="${escapeHTML(t.id)}">${escapeHTML(t.title)}</button><small>${escapeHTML(t.module)}${t.optional ? ' · Optional' : ''}</small></td><td>${escapeHTML(t.difficulty)}</td><td>${escapeHTML(t.status.replaceAll('_',' '))}</td><td><button class="open-test" data-test="${escapeHTML(t.id)}" aria-label="Open ${escapeHTML(t.id)} details">↗</button></td></tr>`).join('');
      $('#test-count').textContent = `${data.total.toLocaleString()} matching tests`;
      $('#test-empty').hidden = data.total > 0;
      $('#page-info').textContent = `Page ${page} of ${Math.max(1, Math.ceil(data.total/data.limit))}`;
      $('#previous-page').disabled = page <= 1;
      $('#next-page').disabled = page*data.limit >= data.total;
    } catch (error) {
      if (sequence !== requestId) return;
      $('#test-rows').replaceChildren();
      $('#test-count').textContent = 'Could not load tests';
      $('#test-error').hidden = false;
    }
  }
  filters.addEventListener('submit', e => {e.preventDefault();page=1;loadTests();});
  filters.addEventListener('input', e => {clearTimeout(timer);page=1;timer=setTimeout(loadTests,e.target.name==='q'?220:0);});
  filters.addEventListener('reset', () => {clearTimeout(timer);page=1;setTimeout(loadTests,0);});
  $('#previous-page').addEventListener('click', () => {page--;loadTests();});
  $('#next-page').addEventListener('click', () => {page++;loadTests();});
  $('#retry-tests').addEventListener('click',loadTests);
  loadTests();
}
