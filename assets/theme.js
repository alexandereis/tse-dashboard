/* Runs in <head>, before the first paint, so the page never flashes the wrong
 * theme. The saved choice wins; without one, the system preference decides.
 * The web font is added from here because a stylesheet inserted by script does
 * not hold back the first paint: if Google Fonts is slow, the page shows up in
 * the system font and swaps later. */
(function () {
  var saved = null;
  try { saved = localStorage.getItem('tema'); } catch (e) { /* private mode */ }
  var light = saved === 'claro' || (saved !== 'escuro' && matchMedia('(prefers-color-scheme: light)').matches);
  document.documentElement.dataset.theme = light ? 'light' : 'dark';

  var font = document.createElement('link');
  font.rel = 'stylesheet';
  font.href = 'https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@75..100,400..800&display=swap';
  document.head.appendChild(font);
})();
