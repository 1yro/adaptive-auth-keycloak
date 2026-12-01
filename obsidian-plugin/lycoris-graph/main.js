'use strict';

// Lycoris : le graphe réel des notes dessiné comme une fleur.
// Invariant : un point = une note Markdown, un tracé = une paire de notes liées. Rien d'autre.
// Le plugin lit l'index d'Obsidian ; il n'écrit aucun fichier et n'utilise pas le réseau.

const { Plugin, ItemView } = require('obsidian');

const VIEW_TYPE = 'lycoris-graph-view';
const SVG_NS = 'http://www.w3.org/2000/svg';
const WIDTH = 680;
const BASE_HEIGHT = 650;
const HEART = [340, 292];
const FOOT = [352, 596];
const SEEDS_PER_ROW = 20;
const SWAP_LIMIT = 600;
const DOMAIN_COLORS = [
  '#e0a12e', '#4c9be8', '#8e7cf0', '#2fb39a', '#e8719b', '#97b83a',
  '#d96b3c', '#5fc3d6', '#b58ad8', '#c9b458', '#7d8ca3', '#58b368',
];

// ---------------------------------------------------------------- Graphe

/**
 * files : [{ path, name, ctime }] ; resolvedLinks : { source: { cible: nombre } }.
 * Les cibles absentes de files (images, PDF) et les liens d'une note vers elle-même sont ignorés.
 */
function buildGraph(files, resolvedLinks) {
  const nodes = files
    .map(({ path, name, ctime }) => ({ path, name, ctime: ctime || 0, domain: domainOf(path) }))
    .sort((a, b) => compare(a.path, b.path));
  const index = new Map(nodes.map((node, i) => [node.path, i]));
  const pairs = new Map();

  for (const [source, targets] of Object.entries(resolvedLinks)) {
    const from = index.get(source);
    if (from === undefined) continue;
    for (const [target, count] of Object.entries(targets)) {
      const to = index.get(target);
      if (to === undefined || to === from || !(count > 0)) continue;
      const a = Math.min(from, to);
      const b = Math.max(from, to);
      const key = `${a}-${b}`;
      const edge = pairs.get(key) || { a, b, aToB: false, bToA: false };
      if (from === a) edge.aToB = true;
      else edge.bToA = true;
      pairs.set(key, edge);
    }
  }

  const edges = [...pairs.values()].sort((x, y) => x.a - y.a || x.b - y.b);
  const neighbours = nodes.map(() => new Set());
  for (const { a, b } of edges) {
    neighbours[a].add(b);
    neighbours[b].add(a);
  }
  return { nodes, edges, neighbours };
}

function compare(a, b) {
  return a < b ? -1 : a > b ? 1 : 0;
}

function domainOf(path) {
  const parts = path.split('/');
  return parts.length > 1 ? parts[parts.length - 2] : 'Racine';
}

// ---------------------------------------------------------------- Géométrie

/** Les rôles viennent des degrés, jamais des noms de notes. */
function assignRoles(graph) {
  const { nodes, neighbours } = graph;
  const byDegree = nodes
    .map((_, i) => i)
    .sort((a, b) => neighbours[b].size - neighbours[a].size || a - b);
  const linked = byDegree.filter((i) => neighbours[i].size > 0);
  const heart = linked.length ? linked[0] : null;
  const foot = heart === null ? null : linked.find((i) => i !== heart && neighbours[heart].has(i));
  return {
    heart,
    foot: foot === undefined ? null : foot,
    crown: linked.filter((i) => i !== heart && i !== foot),
    seeds: byDegree.filter((i) => neighbours[i].size === 0).sort((a, b) => a - b),
  };
}

/** Rapproche sur la couronne les notes liées entre elles, par échanges successifs. */
function orderCrown(graph, crown) {
  const order = [...crown].sort(
    (a, b) => compare(graph.nodes[a].domain, graph.nodes[b].domain) || a - b,
  );
  if (order.length > SWAP_LIMIT) return order;

  const position = new Map(order.map((node, k) => [node, k]));
  const cost = (node, at, ignored) => {
    let total = 0;
    for (const other of graph.neighbours[node]) {
      if (other !== ignored && position.has(other)) total += Math.abs(at - position.get(other));
    }
    return total;
  };

  for (let pass = 0, improved = true; improved && pass < 20; pass += 1) {
    improved = false;
    for (let i = 0; i < order.length; i += 1) {
      for (let j = i + 1; j < order.length; j += 1) {
        const u = order[i];
        const v = order[j];
        const delta = cost(u, j, v) + cost(v, i, u) - cost(u, i, v) - cost(v, j, u);
        if (delta < 0) {
          order[i] = v;
          order[j] = u;
          position.set(u, j);
          position.set(v, i);
          improved = true;
        }
      }
    }
  }
  return order;
}

/**
 * Positions des notes et courbes de Bézier des liens.
 * Chaque courbe est [départ, contrôle 1, contrôle 2, arrivée].
 */
function computeLayout(graph) {
  const roles = assignRoles(graph);
  const { heart, foot } = roles;
  const positions = new Array(graph.nodes.length);
  const kinds = new Array(graph.nodes.length);
  const polar = new Map();

  const place = (node, point, kind) => {
    positions[node] = point;
    kinds[node] = kind;
  };
  if (heart !== null) place(heart, HEART, 'heart');
  if (foot !== null) place(foot, FOOT, 'foot');

  const crown = orderCrown(graph, roles.crown);
  const radii = crown.length > 40 ? [276, 198, 244, 172, 222] : [268, 205, 238];
  crown.forEach((node, k) => {
    const spread = crown.length === 1 ? 0 : -132 + (264 * k) / (crown.length - 1);
    const angle = (spread * Math.PI) / 180;
    const radius = radii[k % radii.length];
    polar.set(node, { angle, radius });
    // Toutes les pointes restent au-dessus du cœur : les étamines montent sans former de boucle.
    place(
      node,
      [
        HEART[0] + radius * Math.sin(angle * 0.72) * 1.1,
        HEART[1] - 34 - radius * Math.cos(angle * 0.66) * 0.82,
      ],
      'crown',
    );
  });

  roles.seeds.forEach((node, k) => {
    const column = k % SEEDS_PER_ROW;
    const side = column % 2 === 0 ? -1 : 1;
    const x = FOOT[0] + side * (46 + Math.floor(column / 2) * 28);
    place(node, [x, 628 + Math.floor(k / SEEDS_PER_ROW) * 20], 'seed');
  });

  const mix = (point, ratio, dy) => [
    HEART[0] + (point[0] - HEART[0]) * ratio,
    HEART[1] + (point[1] - HEART[1]) * ratio + dy,
  ];
  const footEdges = graph.edges.filter(
    (e) => foot !== null && (e.a === foot || e.b === foot) && e.a !== heart && e.b !== heart,
  );

  const edges = graph.edges.map((edge) => {
    const { a, b } = edge;
    const has = (node) => a === node || b === node;
    const other = (node) => (a === node ? b : a);

    if (foot !== null && has(foot) && has(heart)) {
      return {
        ...edge,
        kind: 'stem',
        from: foot,
        to: heart,
        curves: [[FOOT, [372, 486], [322, 400], HEART]],
      };
    }
    if (foot !== null && has(foot)) {
      // Faisceau : monte le long de la tige puis s'ouvre vers la note.
      const to = other(foot);
      const rank = footEdges.indexOf(edge);
      const offset = (rank - (footEdges.length - 1) / 2) * Math.min(1.5, 24 / footEdges.length);
      const joint = [HEART[0] + offset * 0.4, HEART[1] + 16];
      const { angle, radius } = polar.get(to);
      const tip = positions[to];
      return {
        ...edge,
        kind: 'bundle',
        from: foot,
        to,
        curves: [
          [FOOT, [372 + offset, 486], [322 + offset, 400], joint],
          [
            joint,
            [HEART[0] + Math.sin(angle) * radius * 0.28, HEART[1] - 60],
            [tip[0] - Math.sin(angle) * radius * 0.22, tip[1] + radius * 0.22],
            tip,
          ],
        ],
      };
    }
    if (heart !== null && has(heart)) {
      const to = other(heart);
      const { angle, radius } = polar.get(to);
      const tip = positions[to];
      // Étamine : part vers l'extérieur, presque à plat, puis se recourbe vers le haut.
      const reach = tip[0] - HEART[0];
      const rise = HEART[1] - tip[1];
      const sag = Math.min(1, Math.abs(reach) / 240) * 46;
      return {
        ...edge,
        kind: 'stamen',
        from: heart,
        to,
        curves: [
          [
            HEART,
            [HEART[0] + reach * 0.55, HEART[1] + sag],
            [tip[0] + reach * 0.16, tip[1] + rise * 0.6 + sag * 0.4],
            tip,
          ],
        ],
      };
    }
    // Pétale : ruban fermé, aller et retour entre les deux notes.
    const start = positions[a];
    const end = positions[b];
    return {
      ...edge,
      kind: 'petal',
      from: a,
      to: b,
      curves: [
        [start, mix(start, 0.66, 38), mix(end, 0.66, 38), end],
        [end, mix(end, 0.38, 6), mix(start, 0.38, 6), start],
      ],
    };
  });

  const rows = Math.ceil(roles.seeds.length / SEEDS_PER_ROW);
  return {
    width: WIDTH,
    height: BASE_HEIGHT + Math.max(0, rows - 1) * 20,
    heart,
    foot,
    nodes: graph.nodes.map((node, i) => ({
      ...node,
      index: i,
      kind: kinds[i],
      degree: graph.neighbours[i].size,
      x: positions[i][0],
      y: positions[i][1],
    })),
    edges,
  };
}

function pathData(curves, closed) {
  const text = ([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`;
  const body = curves.map(([, c1, c2, end]) => `C${text(c1)} ${text(c2)} ${text(end)}`).join(' ');
  return `M${text(curves[0][0])} ${body}${closed ? ' Z' : ''}`;
}

/** Ordre de formation : date de création la plus récente des deux notes (indicatif). */
function formationOrder(layout) {
  const rank = { stem: 0, bundle: 1, stamen: 2, petal: 3 };
  const age = (e) => Math.max(layout.nodes[e.a].ctime, layout.nodes[e.b].ctime);
  return layout.edges
    .map((_, i) => i)
    .sort((i, j) => {
      const x = layout.edges[i];
      const y = layout.edges[j];
      return age(x) - age(y) || rank[x.kind] - rank[y.kind] || i - j;
    });
}

function signature(graph) {
  return JSON.stringify([
    graph.nodes.map((n) => n.path),
    graph.edges.map((e) => [e.a, e.b, e.aToB, e.bToA]),
  ]);
}

// ---------------------------------------------------------------- Vue

class LycorisView extends ItemView {
  constructor(leaf) {
    super(leaf);
    this.motion = true;
    this.domain = null;
    this.zoom = { k: 1, x: 0, y: 0 };
    this.signature = null;
    this.knownEdges = null;
    this.refreshTimer = null;
    this.playTimer = null;
  }

  getViewType() {
    return VIEW_TYPE;
  }

  getDisplayText() {
    return 'Lycoris';
  }

  getIcon() {
    return 'flower-2';
  }

  async onOpen() {
    this.buildShell();
    const schedule = () => this.scheduleRefresh();
    const { metadataCache, vault } = this.app;
    this.registerEvent(metadataCache.on('resolved', schedule));
    this.registerEvent(metadataCache.on('resolve', schedule));
    this.registerEvent(vault.on('create', schedule));
    this.registerEvent(vault.on('delete', schedule));
    this.registerEvent(vault.on('rename', schedule));
    this.refresh();
  }

  async onClose() {
    window.clearTimeout(this.refreshTimer);
    this.stopPlaying();
    this.contentEl.replaceChildren();
  }

  scheduleRefresh() {
    window.clearTimeout(this.refreshTimer);
    this.refreshTimer = window.setTimeout(() => this.refresh(), 400);
  }

  buildShell() {
    const root = this.contentEl;
    root.replaceChildren();
    root.classList.add('lycoris');

    const bar = html(root, 'div', 'lycoris-bar');
    this.playButton = html(bar, 'button', null, 'Rejouer la formation');
    this.playButton.addEventListener('click', () => this.togglePlay());
    this.slider = html(bar, 'input', 'lycoris-slider');
    this.slider.type = 'range';
    this.slider.min = '0';
    this.slider.setAttribute('aria-label', 'Formation : nombre de liens affichés');
    this.slider.addEventListener('input', () => {
      this.stopPlaying();
      this.showSteps(Number(this.slider.value));
    });
    this.motionButton = html(bar, 'button');
    this.motionButton.addEventListener('click', () => {
      this.motion = !this.motion;
      this.applyMotion();
    });
    const reset = html(bar, 'button', null, 'Recentrer');
    reset.addEventListener('click', () => {
      this.zoom = { k: 1, x: 0, y: 0 };
      this.applyZoom();
    });

    this.summary = html(root, 'div', 'lycoris-summary');
    this.stage = html(root, 'div', 'lycoris-stage');
    this.legend = html(root, 'div', 'lycoris-legend');
    this.info = html(root, 'div', 'lycoris-info');
    this.info.setAttribute('aria-live', 'polite');
  }

  readGraph() {
    const files = this.app.vault.getMarkdownFiles().map((file) => ({
      path: file.path,
      name: file.basename,
      ctime: file.stat.ctime,
    }));
    return buildGraph(files, this.app.metadataCache.resolvedLinks);
  }

  refresh() {
    const graph = this.readGraph();
    const next = signature(graph);
    if (next === this.signature) return;
    this.signature = next;
    this.stopPlaying();
    this.draw(graph);
  }

  draw(graph) {
    // Retirer l'ancien dessin en premier : la suppression d'un point qui a le focus déclenche
    // « blur », dont le gestionnaire doit encore voir l'ancien graphe et ses éléments.
    this.stage.replaceChildren();
    const layout = computeLayout(graph);
    this.layout = layout;
    this.neighbours = graph.neighbours;
    const domains = [...new Set(layout.nodes.map((n) => n.domain))].sort(compare);
    if (!domains.includes(this.domain)) this.domain = null;
    this.colors = new Map(domains.map((d, i) => [d, DOMAIN_COLORS[i % DOMAIN_COLORS.length]]));

    const seeds = layout.nodes.filter((n) => n.kind === 'seed').length;
    this.summary.textContent =
      `${layout.nodes.length} notes · ${layout.edges.length} liens · ${seeds} sans lien`;

    const svg = svgElement(this.stage, 'svg', {
      class: 'lycoris-svg',
      viewBox: `0 0 ${layout.width} ${layout.height}`,
      role: 'group',
      'aria-label': 'Graphe des notes en forme de lycoris',
    });
    this.svg = svg;
    this.viewport = svgElement(svg, 'g', {});
    const sway = svgElement(this.viewport, 'g', { class: 'lycoris-sway' });
    const layers = {};
    for (const kind of ['petal', 'bundle', 'stamen', 'stem']) layers[kind] = svgElement(sway, 'g', {});
    const dots = svgElement(sway, 'g', {});

    // Une nouvelle paire de notes se dessine progressivement.
    const keyOf = (e) => `${layout.nodes[e.a].path}\n${layout.nodes[e.b].path}`;
    const previous = this.knownEdges;
    this.knownEdges = new Set(layout.edges.map(keyOf));

    this.edgeElements = layout.edges.map((edge) => {
      const fresh = previous !== null && !previous.has(keyOf(edge));
      const group = svgElement(layers[edge.kind], 'g', {
        class: `lycoris-edge lycoris-${edge.kind}${fresh ? ' is-new' : ''}`,
      });
      const closed = edge.kind === 'petal';
      const d = pathData(edge.curves, closed);
      svgElement(group, 'path', { d, class: 'lycoris-line', pathLength: '1' });
      const hit = svgElement(group, 'path', { d, class: 'lycoris-hit' });
      hit.addEventListener('pointerenter', () => this.focusEdge(edge));
      hit.addEventListener('pointerleave', () => this.clearFocus());
      return group;
    });

    this.nodeElements = layout.nodes.map((node) => {
      const big = node.kind === 'heart' || node.kind === 'foot';
      const radius = big ? 9 : Math.min(8, 3 + Math.sqrt(node.degree) * 0.9);
      const group = svgElement(dots, 'g', {
        class: `lycoris-node lycoris-node-${node.kind}`,
        tabindex: '0',
        role: 'button',
        'aria-label': `${node.name}, ${node.degree} lien(s). Ouvrir la note.`,
      });
      svgElement(group, 'circle', { cx: node.x, cy: node.y, r: radius, fill: this.colors.get(node.domain) });
      svgElement(group, 'circle', { cx: node.x, cy: node.y, r: 12, class: 'lycoris-target' });
      group.addEventListener('pointerenter', () => this.focusNode(node));
      group.addEventListener('pointerleave', () => this.clearFocus());
      group.addEventListener('focus', () => this.focusNode(node));
      group.addEventListener('blur', () => this.clearFocus());
      group.addEventListener('click', () => {
        if (!this.dragged) this.openNote(node);
      });
      group.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        this.openNote(node);
      });
      return group;
    });

    this.label = svgElement(this.viewport, 'text', { class: 'lycoris-label', 'text-anchor': 'middle' });
    this.bindZoom(svg);
    this.applyZoom();
    this.applyMotion();
    this.drawLegend(domains);

    this.order = formationOrder(layout);
    this.slider.max = String(this.order.length);
    this.slider.value = this.slider.max;
    this.showSteps(this.order.length);
    this.clearFocus();
  }

  drawLegend(domains) {
    this.legend.replaceChildren();
    for (const domain of domains) {
      const button = html(this.legend, 'button', 'lycoris-chip');
      const swatch = html(button, 'span', 'lycoris-swatch');
      swatch.style.backgroundColor = this.colors.get(domain);
      html(button, 'span', null, domain);
      button.setAttribute('aria-pressed', String(this.domain === domain));
      button.addEventListener('click', () => {
        this.domain = this.domain === domain ? null : domain;
        this.drawLegend(domains);
        this.clearFocus();
      });
    }
  }

  openNote(node) {
    this.app.workspace.openLinkText(node.path, '', 'tab');
  }

  highlight(keepNode, keepEdge) {
    this.layout.nodes.forEach((node, i) => {
      this.nodeElements[i].classList.toggle('is-dimmed', !keepNode(node));
    });
    this.layout.edges.forEach((edge, i) => {
      this.edgeElements[i].classList.toggle('is-dimmed', !keepEdge(edge));
    });
  }

  showLabel(node) {
    const x = Math.max(110, Math.min(this.layout.width - 110, node.x));
    this.label.setAttribute('x', String(x));
    this.label.setAttribute('y', String(Math.max(18, node.y - 15)));
    this.label.textContent = node.name;
  }

  focusNode(node) {
    const near = this.neighbours[node.index];
    this.highlight(
      (n) => n.index === node.index || near.has(n.index),
      (e) => e.a === node.index || e.b === node.index,
    );
    this.showLabel(node);
    const names = [...near].map((i) => this.layout.nodes[i].name).join(', ');
    this.info.textContent = `${node.path} · ${node.degree} lien(s)${names ? ` : ${names}` : ''}`;
  }

  focusEdge(edge) {
    this.highlight(
      (n) => n.index === edge.a || n.index === edge.b,
      (e) => e === edge,
    );
    const a = this.layout.nodes[edge.a].name;
    const b = this.layout.nodes[edge.b].name;
    this.label.textContent = '';
    if (edge.aToB && edge.bToA) this.info.textContent = `${a} ↔ ${b} (liens dans les deux sens)`;
    else this.info.textContent = edge.aToB ? `${a} → ${b}` : `${b} → ${a}`;
  }

  clearFocus() {
    const inDomain = (i) => this.layout.nodes[i].domain === this.domain;
    this.highlight(
      (n) => this.domain === null || n.domain === this.domain,
      (e) => this.domain === null || inDomain(e.a) || inDomain(e.b),
    );
    this.label.textContent = '';
    if (this.layout.edges.length === 0) {
      this.info.textContent = 'Aucun lien entre les notes pour le moment : la fleur n’a pas encore poussé.';
    } else {
      this.info.textContent = 'Survoler un point ou un filament ; cliquer sur un point ouvre la note.';
    }
  }

  showSteps(count) {
    const visible = new Set(this.order.slice(0, count));
    const grown = new Set();
    this.layout.edges.forEach((edge, i) => {
      this.edgeElements[i].classList.toggle('is-hidden', !visible.has(i));
      if (visible.has(i)) grown.add(edge.a).add(edge.b);
    });
    this.layout.nodes.forEach((node, i) => {
      this.nodeElements[i].classList.toggle('is-hidden', node.degree > 0 && !grown.has(i));
    });
  }

  togglePlay() {
    if (this.playTimer !== null) {
      this.stopPlaying();
      return;
    }
    if (!this.order.length) return;
    let step = Number(this.slider.value);
    if (step >= this.order.length) step = 0;
    this.playButton.textContent = 'Pause';
    const stride = Math.max(1, Math.ceil(this.order.length / 120));
    const advance = () => {
      this.slider.value = String(step);
      this.showSteps(step);
      if (step >= this.order.length) this.stopPlaying();
      step = Math.min(this.order.length, step + stride);
    };
    this.playTimer = window.setInterval(advance, 90);
    advance();
  }

  stopPlaying() {
    window.clearInterval(this.playTimer);
    this.playTimer = null;
    if (this.playButton) this.playButton.textContent = 'Rejouer la formation';
  }

  applyMotion() {
    this.contentEl.classList.toggle('is-still', !this.motion);
    this.motionButton.textContent = this.motion ? 'Figer' : 'Animer';
  }

  applyZoom() {
    const { k, x, y } = this.zoom;
    this.viewport.setAttribute('transform', `translate(${x} ${y}) scale(${k})`);
  }

  bindZoom(svg) {
    const toLocal = (event) => {
      const matrix = svg.getScreenCTM();
      if (!matrix) return null;
      const point = svg.createSVGPoint();
      point.x = event.clientX;
      point.y = event.clientY;
      return point.matrixTransform(matrix.inverse());
    };

    svg.addEventListener(
      'wheel',
      (event) => {
        const point = toLocal(event);
        if (!point) return;
        event.preventDefault();
        const { k, x, y } = this.zoom;
        const next = Math.max(0.5, Math.min(5, k * Math.exp(-event.deltaY * 0.0015)));
        const ratio = next / k;
        this.zoom = { k: next, x: point.x - (point.x - x) * ratio, y: point.y - (point.y - y) * ratio };
        this.applyZoom();
      },
      { passive: false },
    );

    let origin = null;
    this.dragged = false;
    svg.addEventListener('pointerdown', (event) => {
      this.dragged = false;
      const point = toLocal(event);
      if (event.button === 0 && point) origin = { point, zoom: { ...this.zoom }, x: event.clientX, y: event.clientY };
    });
    svg.addEventListener('pointermove', (event) => {
      if (!origin || !(event.buttons & 1)) return;
      // En deçà du seuil, le geste reste un clic.
      if (!this.dragged && Math.hypot(event.clientX - origin.x, event.clientY - origin.y) < 5) return;
      if (!this.dragged) svg.setPointerCapture(event.pointerId);
      this.dragged = true;
      const point = toLocal(event);
      if (!point) return;
      this.zoom = {
        k: origin.zoom.k,
        x: origin.zoom.x + point.x - origin.point.x,
        y: origin.zoom.y + point.y - origin.point.y,
      };
      this.applyZoom();
    });
    svg.addEventListener('pointerup', () => {
      origin = null;
    });
  }
}

function html(parent, tag, className, text) {
  const element = parent.ownerDocument.createElement(tag);
  if (className) element.className = className;
  if (text) element.textContent = text;
  parent.appendChild(element);
  return element;
}

function svgElement(parent, tag, attributes) {
  const element = parent.ownerDocument.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, String(value));
  parent.appendChild(element);
  return element;
}

// ---------------------------------------------------------------- Plugin

class LycorisPlugin extends Plugin {
  async onload() {
    this.registerView(VIEW_TYPE, (leaf) => new LycorisView(leaf));
    this.addRibbonIcon('flower-2', 'Ouvrir le lycoris', () => this.openView());
    this.addCommand({ id: 'open', name: 'Ouvrir la fleur', callback: () => this.openView() });
  }

  async openView() {
    const { workspace } = this.app;
    let leaf = workspace.getLeavesOfType(VIEW_TYPE)[0];
    if (!leaf) {
      leaf = workspace.getLeaf('tab');
      await leaf.setViewState({ type: VIEW_TYPE, active: true });
    }
    await workspace.revealLeaf(leaf);
  }
}

module.exports = LycorisPlugin;
// Fonctions pures exposées pour les tests.
module.exports.core = { buildGraph, assignRoles, computeLayout, pathData, formationOrder, signature };
