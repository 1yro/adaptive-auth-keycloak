'use strict';

// node --test obsidian-plugin/lycoris-graph/test/*.test.js  (aucune dépendance)
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');

// « obsidian » n'existe que dans l'application : substitut minimal pour charger le plugin.
const load = Module._load;
Module._load = function (request, ...rest) {
  if (request === 'obsidian') return { Plugin: class {}, ItemView: class {} };
  return load.call(this, request, ...rest);
};
const { core } = require('../main.js');
Module._load = load;

const { buildGraph, assignRoles, computeLayout, pathData, formationOrder, signature } = core;

const files = (...names) => names.map((n, i) => ({ path: `${n}.md`, name: n, ctime: i }));
const links = (...pairs) => {
  const result = {};
  for (const [a, b] of pairs) {
    result[`${a}.md`] ||= {};
    result[`${a}.md`][`${b}.md`] = 1;
  }
  return result;
};

/** Graphe pseudo-aléatoire reproductible. */
function randomGraph(seed, size, linkCount) {
  let state = seed;
  const next = (max) => {
    state = (state * 48271) % 2147483647;
    return state % max;
  };
  const names = Array.from({ length: size }, (_, i) => `d${i % 7}/n${i}`);
  const pairs = Array.from({ length: linkCount }, () => [names[next(size)], names[next(size)]]);
  return buildGraph(files(...names), links(...pairs));
}

/** Les propriétés qui garantissent qu'aucune connexion n'est inventée ni oubliée. */
function assertFaithful(graph, layout) {
  assert.equal(layout.nodes.length, graph.nodes.length, 'un point par note');
  const keys = (edges) => edges.map((e) => `${e.a}-${e.b}`).sort();
  assert.deepEqual(keys(layout.edges), keys(graph.edges), 'un tracé par lien');

  const point = (i) => [layout.nodes[i].x, layout.nodes[i].y];
  for (const edge of layout.edges) {
    assert.deepEqual([edge.from, edge.to].sort((x, y) => x - y), [edge.a, edge.b]);
    const { curves } = edge;
    assert.deepEqual(curves[0][0], point(edge.from), 'départ sur la note');
    for (let i = 1; i < curves.length; i += 1) {
      assert.deepEqual(curves[i][0], curves[i - 1][3], 'tracé continu');
    }
    if (edge.kind === 'petal') {
      assert.deepEqual(curves[0][3], point(edge.to), 'pétale : passe par la seconde note');
      assert.deepEqual(curves.at(-1)[3], point(edge.from), 'pétale : refermé');
    } else {
      assert.deepEqual(curves.at(-1)[3], point(edge.to), 'arrivée sur la note');
    }
    assert.doesNotMatch(pathData(curves, false), /NaN|Infinity|undefined/);
  }
  for (const node of layout.nodes) {
    assert.ok(node.x >= 0 && node.x <= layout.width, `x hors cadre : ${node.x}`);
    assert.ok(node.y >= 0 && node.y <= layout.height, `y hors cadre : ${node.y}`);
  }
}

test('les liens réciproques et répétés forment un seul tracé orienté dans les deux sens', () => {
  const graph = buildGraph(files('a', 'b'), { 'a.md': { 'b.md': 3 }, 'b.md': { 'a.md': 1 } });
  assert.deepEqual(graph.edges, [{ a: 0, b: 1, aToB: true, bToA: true }]);
});

test('ni lien vers soi-même, ni image, ni source inconnue, ni compte nul', () => {
  const graph = buildGraph(files('a', 'b'), {
    'a.md': { 'a.md': 1, 'schema.png': 2, 'b.md': 0 },
    'absent.md': { 'a.md': 1 },
  });
  assert.equal(graph.edges.length, 0);
});

test('le sens d’un lien est conservé', () => {
  const [edge] = buildGraph(files('a', 'b'), links(['b', 'a'])).edges;
  assert.equal(edge.aToB, false);
  assert.equal(edge.bToA, true);
});

test('les rôles suivent les degrés, pas les noms', () => {
  const graph = buildGraph(
    files('a', 'b', 'c', 'd', 'e'),
    links(['c', 'a'], ['c', 'b'], ['c', 'd'], ['d', 'a']),
  );
  const roles = assignRoles(graph);
  assert.equal(graph.nodes[roles.heart].name, 'c');
  assert.equal(graph.nodes[roles.foot].name, 'a');
  assert.deepEqual(roles.seeds.map((i) => graph.nodes[i].name), ['e']);
});

for (const [label, graph] of [
  ['coffre vide', buildGraph([], {})],
  ['une seule note', buildGraph(files('a'), {})],
  ['deux notes liées', buildGraph(files('a', 'b'), links(['a', 'b']))],
  ['trois notes en chaîne', buildGraph(files('a', 'b', 'c'), links(['a', 'b'], ['b', 'c']))],
  ['aucune note liée', buildGraph(files(...Array.from({ length: 90 }, (_, i) => `n${i}`)), {})],
  [
    'groupes séparés',
    buildGraph(files('a', 'b', 'c', 'd', 'e'), links(['a', 'b'], ['c', 'd'], ['d', 'e'])),
  ],
  ['graphe moyen', randomGraph(7, 28, 70)],
  ['grand graphe', randomGraph(11, 400, 1200)],
]) {
  test(`fidélité au graphe : ${label}`, () => assertFaithful(graph, computeLayout(graph)));
}

test('cinquante graphes aléatoires restent fidèles', () => {
  for (let seed = 1; seed <= 50; seed += 1) {
    const graph = randomGraph(seed, 2 + (seed % 40), seed * 3);
    assertFaithful(graph, computeLayout(graph));
  }
});

test('même graphe, même dessin, quel que soit l’ordre des fichiers', () => {
  const list = files('a', 'b', 'c', 'd');
  const map = links(['a', 'b'], ['a', 'c'], ['b', 'c'], ['c', 'd']);
  const first = computeLayout(buildGraph(list, map));
  const second = computeLayout(buildGraph([...list].reverse(), map));
  assert.deepEqual(first, second);
});

test('la signature change quand un lien apparaît', () => {
  const before = buildGraph(files('a', 'b', 'c'), links(['a', 'b']));
  const after = buildGraph(files('a', 'b', 'c'), links(['a', 'b'], ['b', 'c']));
  assert.notEqual(signature(before), signature(after));
  assert.equal(signature(before), signature(buildGraph(files('a', 'b', 'c'), links(['a', 'b']))));
});

test('la formation passe par chaque lien une seule fois, les plus anciens d’abord', () => {
  const layout = computeLayout(
    buildGraph(files('a', 'b', 'c', 'd'), links(['a', 'b'], ['a', 'c'], ['c', 'd'])),
  );
  const order = formationOrder(layout);
  assert.deepEqual([...order].sort(), [0, 1, 2]);
  assert.equal(layout.edges[order.at(-1)].b, 3, 'le lien vers la note la plus récente vient en dernier');
});

test('le code n’écrit rien dans le coffre et n’utilise pas le réseau', () => {
  const source = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.doesNotMatch(source, /\b(fetch|XMLHttpRequest|WebSocket|requestUrl|eval)\b/);
  assert.doesNotMatch(source, /innerHTML|saveData|require\('(fs|child_process|http|https|net)'\)/);
  assert.doesNotMatch(source, /vault\.(create|modify|delete|rename|trash|process|append)\(|adapter\.(write|remove)/);
});
