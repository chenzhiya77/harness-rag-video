/**
 * Scene theme switch. Each composition calls setTheme() at the top of its render, before any
 * child renders (Remotion renders one composition per tab, so module state is safe here).
 * Shared pieces (characters, finishing) read it to pick grading / lights / particle colours.
 */
export type ThemeName = 'dusk' | 'desert';
export const THEME = {name: 'dusk' as ThemeName};
export const setTheme = (n: ThemeName) => {
  THEME.name = n;
};
export const isDesert = () => THEME.name === 'desert';
