// Light or dark. Follows the device until the reader picks one, then remembers that choice in this
// browser. Loaded as a plain script in <head>, before the stylesheet, so the page never flashes.
(function () {
  const KEY = "atlas-theme", root = document.documentElement;
  const read = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
  const saved = read();
  if (saved === "dark" || saved === "light") root.dataset.theme = saved;
  const isDark = () => (root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches);
  window.atlasTheme = {
    isDark,
    toggle() {
      root.dataset.theme = isDark() ? "light" : "dark";
      try { localStorage.setItem(KEY, root.dataset.theme); } catch { /* private mode: applies to this page only */ }
    },
  };
})();
