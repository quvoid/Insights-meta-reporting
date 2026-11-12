// Based on ui.mantine.dev FaqSimple.
import { Accordion } from '@mantine/core';
import Provider from './Provider.jsx';

export default function Faq({ items }) {
  return (
    <Provider>
      <Accordion variant="separated" radius="lg" maw={820}>
        {items.map(([q, a]) => (
          <Accordion.Item key={q} value={q}>
            <Accordion.Control fw={600}>{q}</Accordion.Control>
            <Accordion.Panel c="dimmed">{a}</Accordion.Panel>
          </Accordion.Item>
        ))}
      </Accordion>
    </Provider>
  );
}
