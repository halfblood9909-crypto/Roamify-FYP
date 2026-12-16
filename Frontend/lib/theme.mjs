export const THEME_KEY = 'roamify-theme';
export const themeBootstrap = `(function(){var mode='system';try{var saved=localStorage.getItem('${THEME_KEY}');if(['system','light','dark'].includes(saved))mode=saved;}catch(e){}document.documentElement.dataset.theme=mode==='system'?(window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'):mode;})();`;
export function applyTheme(mode) {
  document.documentElement.dataset.theme = mode === 'system'
    ? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : mode;
}
