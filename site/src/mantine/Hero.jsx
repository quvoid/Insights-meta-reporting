// Based on ui.mantine.dev HeroTitle: a big two-line title, one line under it, two buttons.
import { Button, Container, Group, Text, Title } from '@mantine/core';
import { IconArrowRight } from '@tabler/icons-react';
import Provider from './Provider.jsx';

export default function Hero({ signup }) {
  return (
    <Provider>
      <Container size="md" pt={{ base: 56, sm: 88 }} pb={40} ta="center" className="hero3">
        <Title order={1} className="hero3-t rise" style={{ '--d': 0 }}>Your competitors’ ads.<br />Every week.</Title>
        <Text c="dimmed" fz={{ base: 17, sm: 20 }} mt="lg" className="rise" style={{ '--d': 1 }}>Meta, Google, YouTube and the creators they pay, in one brief.</Text>
        <Group justify="center" mt={32} className="rise" style={{ '--d': 2 }}>
          <Button component="a" href={signup} size="lg" rightSection={<IconArrowRight size={18} />} className="go">Start free</Button>
          <Button component="a" href="/features" size="lg" variant="default">Features</Button>
        </Group>
      </Container>
    </Provider>
  );
}
