// The same cost code in JavaScript, run through the language-neutral protocol:
//   python ../run.py --yours "cmd:node examples/typical_table.mjs"
// stdin: a JSON array of scenarios; stdout: a JSON array of USD totals (null = cannot price).
const PRICES = {
  'claude-opus-5-5': [4, 20], 'claude-sonnet-5-5': [2, 10], 'claude-haiku-5-5': [0.1, 0.5],
  'gpt-6.2-sol': [2, 10], 'gpt-5.5': [5, 30], 'gemini-3.1-pro-preview': [2, 12],
};
let input = '';
process.stdin.on('data', (c) => (input += c));
process.stdin.on('end', () => {
  const out = JSON.parse(input).map(({ model, usage: u }) => {
    const [i, o] = PRICES[model] ?? [0, 0];
    const prompt = Object.entries(u).filter(([k]) => k !== 'output').reduce((a, [, v]) => a + v, 0);
    return (prompt * i + (u.output ?? 0) * o) / 1e6;
  });
  process.stdout.write(JSON.stringify(out));
});
