import { createTheme } from '@mantine/core';

// Mantine theme matched to the dashboard: Inter text, Sora headings, black-and-grey, no brand colour.
export const theme = createTheme({
  fontFamily: "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif",
  headings: { fontFamily: "Sora, system-ui, sans-serif", fontWeight: '600' },
  primaryColor: 'dark',
  primaryShade: { light: 9, dark: 0 },
  defaultRadius: 'md',
  autoContrast: true, // the primary button is near-white in dark mode, so its text must turn dark
  colors: {
    dark: ['#f3f3f5', '#d2d2d8', '#a0a0a9', '#6c6c75', '#34343c', '#26262c', '#151518', '#0c0c0e', '#09090b', '#050506'],
  },
});
