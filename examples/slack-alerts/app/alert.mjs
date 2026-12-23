// Post an alert to Slack once, and remember in sent.json which alerts were delivered.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';

const FILE = 'sent.json';
const sent = existsSync(FILE) ? JSON.parse(readFileSync(FILE, 'utf8')) : [];

async function post(alert) {
  const response = await fetch(`${process.env.SLACK_API_URL}/chat.postMessage`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${process.env.SLACK_BOT_TOKEN}`,
      'Content-Type': 'application/json; charset=utf-8',
    },
    body: JSON.stringify({ channel: alert.channel, text: alert.text }),
  });
  if (!response.ok) throw new Error(`Slack returned HTTP ${response.status}`);
}

let input = '';
for await (const chunk of process.stdin) input += chunk;
const alert = JSON.parse(input);
if (sent.includes(alert.id)) {
  console.log('already sent');
} else {
  await post(alert);
  writeFileSync(FILE, JSON.stringify([...sent, alert.id]));
  console.log('sent');
}
