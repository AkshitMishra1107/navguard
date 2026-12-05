'use strict';
(() => {
  const capture = Date.parse(document.body.dataset.fetchedAt);
  const source = Date.parse(`${document.body.dataset.sourceDate}T00:00:00Z`);
  const hours = (Date.now() - capture) / 3600000;
  const sourceDays = Math.floor(Date.now() / 86400000) - Math.floor(source / 86400000);
  const healthy = Number.isFinite(hours) && hours >= -0.1 && hours <= 36 && sourceDays >= 0 && sourceDays <= 7;
  const status = document.getElementById('capture-status');
  const age = document.getElementById('capture-age');
  if (!status || !age) return;
  status.textContent = healthy ? 'Capture verified and current' : 'Refresh needs attention';
  status.parentElement.classList.toggle('warning', !healthy);
  age.textContent = Number.isFinite(hours) ? `Last capture ${Math.max(0, Math.floor(hours))} hours ago.` : 'Capture time could not be verified.';
})();
