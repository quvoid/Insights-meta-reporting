// Based on ui.mantine.dev FeaturesCards: icon, title, one line, each card a link to its feature page.
import { Card, SimpleGrid, Text, ThemeIcon, Title } from '@mantine/core';
import { IconBrandMeta, IconBrandGoogle, IconBrandYoutube, IconUsers, IconLanguage, IconFileAnalytics } from '@tabler/icons-react';
import Provider from './Provider.jsx';

const ICONS = {
  'meta-ad-library-tracker': IconBrandMeta, 'google-ads-transparency': IconBrandGoogle, 'youtube-ad-tracking': IconBrandYoutube,
  'instagram-creator-partnerships': IconUsers, 'regional-language-ads': IconLanguage, 'competitive-brief': IconFileAnalytics,
};

export default function Features({ items, heading = 3 }) {
  return (
    <Provider>
      <SimpleGrid cols={{ base: 1, sm: 2, md: 3 }} spacing="md">
        {items.map((f, i) => {
          const Icon = ICONS[f.slug];
          return (
            <Card key={f.slug} component="a" href={`/features/${f.slug}`} padding="xl" radius="lg" className="fcard reveal" style={{ '--i': i }}>
              <ThemeIcon size={44} radius="md" variant="filled" color="dark"><Icon size={22} stroke={1.6} /></ThemeIcon>
              <Title order={heading} fz={19} mt="md" lts="-.02em">{f.nav}</Title>
              <Text c="dimmed" fz="sm" mt={6}>{f.short}</Text>
            </Card>
          );
        })}
      </SimpleGrid>
    </Provider>
  );
}
