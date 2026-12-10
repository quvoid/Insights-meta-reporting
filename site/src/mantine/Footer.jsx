// Based on ui.mantine.dev FooterLinks.
import { Container, Group, Stack, Text, Anchor, Title } from '@mantine/core';
import Provider from './Provider.jsx';

const COLS = (login) => [
  ['Product', [['/features', 'Features'], [login, 'Open dashboard']]],
  ['Legal', [['/legal/privacy', 'Privacy'], ['/legal/terms', 'Terms']]],
];

export default function Footer({ login }) {
  return (
    <Provider>
      <footer className="ftr">
        <Container size="lg" py={48}>
          <Group justify="space-between" align="flex-start" gap={40}>
            <Stack gap={10} maw={340}>
              <a href="/" className="mark">Schbang<i>×</i>Creator Ads<span aria-hidden="true" /></a>
              <Text size="sm" c="dimmed">Public ad libraries and public Instagram data only. Built by Schbang.</Text>
            </Stack>
            <Group gap={56} align="flex-start" component="nav" aria-label="Footer">
              {COLS(login).map(([h, links]) => (
                <Stack key={h} gap={8}>
                  <Title order={2} fz={12} tt="uppercase" lts=".06em" ff="Inter, sans-serif">{h}</Title>
                  {links.map(([href, l]) => <Anchor key={l} href={href} size="sm" c="dimmed">{l}</Anchor>)}
                </Stack>
              ))}
            </Group>
          </Group>
        </Container>
      </footer>
    </Provider>
  );
}
