(() => {
  const app = document.querySelector('[data-directory-app]');
  if (!app) return;

  const queryInput = app.querySelector('[data-directory-query]');
  const queryForm = app.querySelector('[data-directory-form]');
  const recordList = app.querySelector('[data-record-list]');
  const resultCount = app.querySelector('[data-result-count]');
  const emptyState = app.querySelector('[data-empty-state]');
  const clearButton = app.querySelector('[data-clear-search]');
  const disclosure = app.querySelector('[data-directory-disclosure]');
  const categoryInputs = [...app.querySelectorAll('input[name="category"]')];
  const params = new URLSearchParams(window.location.search);
  let records = [];

  const categoryLabels = {
    licenses: 'Licenses & accreditations',
    vaults: 'Vault certification',
    instruments: 'Certified instrument'
  };

  const formatDate = (value) => {
    if (!value) return 'Date not recorded';
    const parsed = new Date(value);
    return Number.isNaN(parsed.valueOf())
      ? value
      : new Intl.DateTimeFormat('en-ZA', { day: '2-digit', month: 'short', year: 'numeric' }).format(parsed);
  };

  const makeElement = (tag, className, text) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  };

  const renderRecord = (record) => {
    const article = makeElement('article', 'record-row');
    const category = makeElement('div', 'record-category', categoryLabels[record.category] ?? record.category);
    const content = makeElement('div', 'record-content');
    const title = makeElement('h2', null, record.title);
    const entity = makeElement('p', 'record-entity', record.entity || 'Entity not recorded');
    const identifiers = makeElement('div', 'record-identifiers');

    (record.identifiers ?? []).forEach((identifier) => {
      identifiers.append(makeElement('code', null, identifier));
    });

    const meta = makeElement('dl', 'record-meta');
    const fields = [
      ['Record status', record.recordedStatus],
      ['Recorded', formatDate(record.recordedAt)],
      ['Source', record.sourceLabel]
    ];
    fields.forEach(([label, value]) => {
      const wrapper = document.createElement('div');
      wrapper.append(makeElement('dt', null, label), makeElement('dd', null, value || 'Not recorded'));
      meta.append(wrapper);
    });

    const verification = makeElement('p', `verification verification-${String(record.verification).toLowerCase().replaceAll('_', '-')}`, record.verificationLabel);
    content.append(title, entity, identifiers, meta, verification);
    article.append(category, content);
    return article;
  };

  const searchableText = (record) => JSON.stringify({
    title: record.title,
    entity: record.entity,
    category: record.category,
    status: record.recordedStatus,
    identifiers: record.identifiers,
    type: record.recordType,
    details: record.details
  }).toLowerCase();

  const render = () => {
    const query = queryInput.value.trim().toLowerCase();
    const category = categoryInputs.find((input) => input.checked)?.value ?? 'all';
    const visible = records.filter((record) => {
      const categoryMatches = category === 'all' || record.category === category;
      const queryMatches = !query || searchableText(record).includes(query);
      return categoryMatches && queryMatches;
    });

    recordList.replaceChildren(...visible.map(renderRecord));
    resultCount.textContent = String(visible.length);
    emptyState.hidden = visible.length !== 0;

    const nextParams = new URLSearchParams();
    if (queryInput.value.trim()) nextParams.set('q', queryInput.value.trim());
    if (category !== 'all') nextParams.set('category', category);
    const nextUrl = `${window.location.pathname}${nextParams.size ? `?${nextParams}` : ''}`;
    window.history.replaceState(null, '', nextUrl);
  };

  queryForm.addEventListener('submit', (event) => { event.preventDefault(); render(); });
  queryInput.addEventListener('input', render);
  categoryInputs.forEach((input) => input.addEventListener('change', render));
  clearButton.addEventListener('click', () => {
    queryInput.value = '';
    categoryInputs[0].checked = true;
    queryInput.focus();
    render();
  });

  fetch('/data/directory.json')
    .then((response) => response.ok ? response.json() : Promise.reject(new Error(`HTTP ${response.status}`)))
    .then((directory) => {
      records = directory.records ?? [];
      disclosure.textContent = directory.disclosure;
      app.querySelector('[data-directory-total]').textContent = String(directory.counts.total);
      Object.entries(directory.counts).forEach(([key, value]) => {
        const target = app.querySelector(`[data-filter-count="${key}"]`);
        if (target) target.textContent = String(value);
      });

      const requestedCategory = params.get('category');
      const categoryInput = categoryInputs.find((input) => input.value === requestedCategory);
      if (categoryInput) categoryInput.checked = true;
      queryInput.value = params.get('q') ?? '';
      app.setAttribute('aria-busy', 'false');
      render();
    })
    .catch(() => {
      app.setAttribute('aria-busy', 'false');
      disclosure.textContent = 'The public directory is temporarily unavailable. No records can be shown.';
      resultCount.textContent = '0';
      emptyState.hidden = false;
      emptyState.querySelector('strong').textContent = 'Directory unavailable';
      emptyState.querySelector('p').textContent = 'Please try again after the service has recovered.';
    });
})();