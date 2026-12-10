// Based on ui.mantine.dev EmailBanner: one closing call to action.
import { Button, Container, Group, Paper, Text, Title } from '@mantine/core';
import { IconArrowRight } from '@tabler/icons-react';
import Provider from './Provider.jsx';

export default function Cta({ signup, line = 'Get your first brief this week.' }) {
  return (
    <Provider>
      <Container size="lg" my={64}>
        <Paper radius="xl" p={{ base: 28, sm: 44 }} className="cta2 reveal">
          <Group justify="space-between" gap="lg">
            <div>
              <Title order={2} fz={{ base: 24, sm: 32 }} lts="-.03em">{line}</Title>
              <Text c="dimmed" mt={6}>Free during early access.</Text>
            </div>
            <Button component="a" href={signup} size="lg" rightSection={<IconArrowRight size={18} />} className="go">Open dashboard</Button>
          </Group>
        </Paper>
      </Container>
    </Provider>
  );
}
