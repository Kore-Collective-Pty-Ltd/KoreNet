(() => {
  const toggle = document.querySelector('[data-nav-toggle]');
  const nav = document.querySelector('[data-nav]');

  if (toggle && nav) {
    toggle.addEventListener('click', () => {
      const open = toggle.getAttribute('aria-expanded') === 'true';
      toggle.setAttribute('aria-expanded', String(!open));
      nav.classList.toggle('open', !open);
    });
  }

  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('revealed');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });

  document.querySelectorAll('.reveal').forEach((element) => observer.observe(element));

  fetch('/data/directory.json')
    .then((response) => response.ok ? response.json() : Promise.reject(new Error('Directory unavailable')))
    .then((directory) => {
      Object.entries(directory.counts ?? {}).forEach(([category, count]) => {
        document.querySelectorAll(`[data-record-count="${category}"]`).forEach((element) => {
          element.textContent = String(count);
        });
      });
    })
    .catch(() => {
      document.querySelectorAll('[data-record-count]').forEach((element) => {
        element.textContent = '--';
      });
    });
})();