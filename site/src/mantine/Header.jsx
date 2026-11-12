// Based on ui.mantine.dev HeaderSimple: links on desktop, a burger and drawer on phones.
import { Burger, Button, Container, Drawer, Group, Stack, Anchor } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import Provider from './Provider.jsx';

const LINKS = [['/features', 'Features']];

function Inner({ path, login, signup }) {
  const [open, { toggle, close }] = useDisclosure(false);
  return (
    <header className="hdr">
      <Container size="lg" h={64} className="hdr-in">
        <a href="/" className="mark" aria-label="Schbang × Creator Ads home">Schbang<i>×</i>Creator Ads<span aria-hidden="true" /></a>
        <Group gap={24} visibleFrom="sm" component="nav" aria-label="Main">
          {LINKS.map(([href, label]) => (
            <Anchor key={href} href={href} c="dimmed" underline="never" fw={500} className="hdr-link" data-active={path.startsWith(href) || undefined}>{label}</Anchor>
          ))}
        </Group>
        <Group gap="sm" ml="auto" visibleFrom="sm">
          <Button component="a" href={login} variant="subtle" color="gray">Sign in</Button>
          <Button component="a" href={signup}>Start free</Button>
        </Group>
        <Burger opened={open} onClick={toggle} hiddenFrom="sm" ml="auto" size="sm" aria-label="Open menu" />
      </Container>
      <Drawer opened={open} onClose={close} size="100%" hiddenFrom="sm" title="Menu" zIndex={1000}>
        <Stack gap="md">
          <Anchor href="/" fz="lg" c="var(--mantine-color-text)">Home</Anchor>
          {LINKS.map(([href, label]) => <Anchor key={href} href={href} fz="lg" c="var(--mantine-color-text)">{label}</Anchor>)}
          <Button component="a" href={login} variant="default" size="md">Sign in</Button>
          <Button component="a" href={signup} size="md">Start free</Button>
        </Stack>
      </Drawer>
    </header>
  );
}

export default function Header(props) { return <Provider><Inner {...props} /></Provider>; }
