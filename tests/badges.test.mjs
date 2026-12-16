import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
test('result badges use fixed classes and text nodes for unrecognized values', () => {
  const nodes = new Map();
  const node = () => ({ scrollIntoView() {}, children: [], textContent: '', className: '',
    replaceChildren(...children) { this.children = children; },
    appendChild(child) { this.children.push(child); },
    append(...children) { this.children.push(...children); },
    set innerHTML(_) { throw new Error('HTML insertion is forbidden'); } });
  const document = { addEventListener() {}, createElement: node,
    getElementById(id) { if (!nodes.has(id)) nodes.set(id, node()); return nodes.get(id); } };
  const context = vm.createContext({ document });
  vm.runInContext(readFileSync(new URL('../web/app.js', import.meta.url), 'utf8'), context);
  context.renderResult({ confidence: 'unknown value', engine: 'unknown value' });
  assert.equal(nodes.get('conf').children[0].textContent, 'MEDIUM');
  assert.equal(nodes.get('engine').children[0].textContent, 'Rules');
  context.renderResult({ confidence: 'high', engine: 'gemma' });
  assert.equal(nodes.get('conf').children[0].textContent, 'HIGH');
  assert.equal(nodes.get('engine').children[0].textContent, 'Gemma 4');
});
