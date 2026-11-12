import { MantineProvider } from '@mantine/core';
import { theme } from './theme.js';

// Each Astro island renders its own tree, so each one gets the provider.
export default function Provider({ children }) {
  return <MantineProvider theme={theme} defaultColorScheme="auto">{children}</MantineProvider>;
}
