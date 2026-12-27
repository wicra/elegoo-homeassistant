/**
 * Draws a print in 3D, layer by layer: the second part of the Remote page.
 *
 * It reads the light copy of a G-code file that gcode/preview.py makes, where the
 * format is described. Each line is a little bar laid by the graphics card. What
 * is already printed has the colour of its filament, what is still to come is a
 * ghost. The inside of the print only shows at its last layers, and is not drawn
 * further down.
 *
 * Plain WebGL 2, drawn only when something changes.
 */

const SHELL = new Set([0, 4, 5, 6]); // outer wall, skin, support, extra
const EXTRA = 6;
// The layers whose inside can be seen from above
const INSIDE = 12;
// More bars than this and a phone is no longer smooth: fewer, thicker layers do
const MOST = 500000;
const TOOLS = 16;
const PLATE = 256;

const LINES_VERTEX = `#version 300 es
  layout(location=0) in vec4 corner; // along, side, up, face (0: top, 1: side)
  layout(location=1) in vec4 ends;
  layout(location=2) in uvec2 about; // layer, kind + 16 * tool
  uniform mat4 view; uniform vec2 unit; uniform int layer; uniform vec3 colors[${TOOLS}];
  uniform highp sampler2D layers;
  out vec3 normal; out vec3 color; flat out float fresh;
  void main() {
    vec4 on = texelFetch(layers, ivec2(int(about.x) & 1023, int(about.x) >> 10), 0);
    vec2 from = ends.xy * unit.x, to = ends.zw * unit.x;
    vec2 way = to - from; float far = length(way);
    way = far > 0.0 ? way / far : vec2(1, 0);
    vec2 aside = vec2(-way.y, way.x);
    vec2 at = mix(from, to, corner.x) + way * (corner.x * 2.0 - 1.0) * 0.2 + aside * corner.y * 0.23;
    normal = corner.w < 0.5 ? vec3(0, 0, 1) : normalize(vec3(aside * corner.y, corner.z * 0.8 - 0.4));
    color = colors[(int(about.y) >> 4) & ${TOOLS - 1}];
    int kind = int(about.y) & 15;
    if (kind == 5) color = mix(color, vec3(0.55), 0.35);
    fresh = int(about.x) == layer ? 1.0 : 0.0;
    gl_Position = view * vec4(at, on.x - on.y * (1.0 - corner.z), 1);
  }`;
const LINES_FRAGMENT = `#version 300 es
  precision mediump float;
  in vec3 normal; in vec3 color; flat in float fresh;
  uniform float ghost; uniform float mark; out vec4 seen;
  void main() {
    vec3 n = normalize(normal);
    float light = 0.42 + 0.5 * max(dot(n, vec3(0.32, -0.42, 0.85)), 0.0) + 0.2 * max(dot(n, vec3(-0.8, 0.5, 0.2)), 0.0);
    vec3 lit = color * light + 0.035;
    lit = mix(lit, vec3(1.0, 0.72, 0.25) * (0.55 + 0.5 * light), fresh * mark * 0.6);
    seen = ghost > 0.0 ? vec4(vec3(0.72, 0.78, 0.86) * light, ghost) : vec4(lit, 1);
  }`;
const PLATE_VERTEX = `#version 300 es
  layout(location=0) in vec4 corner; uniform mat4 view; out vec2 at;
  void main() { at = corner.xy * ${PLATE}.0; gl_Position = view * vec4(at, 0, 1); }`;
const PLATE_FRAGMENT = `#version 300 es
  precision highp float; in vec2 at; out vec4 seen;
  void main() {
    vec2 square = at / 16.0, near = abs(fract(square - 0.5) - 0.5) / fwidth(square);
    float line = 1.0 - min(min(near.x, near.y), 1.0);
    seen = vec4(mix(vec3(0.23, 0.25, 0.28), vec3(0.34, 0.37, 0.41), line), 1);
  }`;

/** Read a copy: the bars of the shell, those of the inside, and the layers. */
export function readLines(buffer) {
  const bytes = new DataView(buffer);
  if (bytes.byteLength < 8 || bytes.getUint32(0) !== 0x454c5031) throw new Error("Not a preview");
  const start = 8 + bytes.getUint32(4, true);
  const { unit, layers } = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 8, start - 8)));
  const numbers = new Int16Array(buffer, start, (buffer.byteLength - start) >> 1);

  const each = (visit) => {
    for (let layer = 0; layer < layers.length; layer++) {
      const end = layers[layer + 1]?.[2] ?? numbers.length;
      for (let at = layers[layer][2]; at < end; at += 2 + 2 * numbers[at]) visit(layer, at, numbers[at], numbers[at + 1]);
    }
  };
  const count = [0, 0];
  each((_, at, points, about) => (count[SHELL.has(about & 15) ? 0 : 1] += points - 1));
  const every = Math.max(1, Math.ceil(count[0] / MOST));
  // 12 bytes a bar: x and y of both ends, its layer, what it is
  const parts = count.map((bars) => ({ data: new Int16Array(bars * 6), ends: new Uint32Array(layers.length + 1) }));
  const filled = [0, 0];
  const box = [Infinity, Infinity, -Infinity, -Infinity];
  const wide = [Infinity, Infinity, -Infinity, -Infinity];
  let last = -1;
  const close = (layer) => {
    for (; last < layer; last++) parts.forEach((part, i) => last >= 0 && (part.ends[last + 1] = filled[i] / 6));
  };
  each((layer, at, points, about) => {
    close(layer);
    const kind = about & 15;
    const i = SHELL.has(kind) ? 0 : 1;
    if (!i && layer % every !== every - 1 && layer !== layers.length - 1) return;
    const { data } = parts[i];
    let to = filled[i];
    for (let p = at + 2; p < at + 2 * points; p += 2) {
      data[to] = numbers[p];
      data[to + 1] = numbers[p + 1];
      data[to + 2] = numbers[p + 2];
      data[to + 3] = numbers[p + 3];
      data[to + 4] = layer;
      data[to + 5] = about;
      to += 6;
    }
    filled[i] = to;
    for (const around of kind === EXTRA ? [wide] : [box, wide])
      for (let p = at + 2; p < at + 2 + 2 * points; p += 2) {
        around[0] = Math.min(around[0], numbers[p]);
        around[1] = Math.min(around[1], numbers[p + 1]);
        around[2] = Math.max(around[2], numbers[p]);
        around[3] = Math.max(around[3], numbers[p + 1]);
      }
  });
  close(layers.length);
  return {
    unit,
    layers,
    every,
    shell: parts[0],
    inside: parts[1],
    box: (box[0] <= box[2] ? box : wide).map((value) => value * unit),
    height: Math.max(...layers.map(([z]) => z), 0.2),
  };
}

/** A filament colour that can be told from the dark behind it. */
function visible(color) {
  const parts = /^#[0-9a-f]{6}/i.test(color ?? "") ? [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16) / 255) : [0.4, 0.62, 0.85];
  const light = 0.3 * parts[0] + 0.59 * parts[1] + 0.11 * parts[2];
  return light < 0.16 ? parts.map((part) => part + 0.16 - light) : parts;
}

const times = (a, b) => {
  const out = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) out[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k];
  return out;
};

export class Preview {
  /** Draw in a canvas; throws when this browser cannot. */
  constructor(canvas) {
    this._canvas = canvas;
    this._turn = -0.6;
    this._tilt = 0.55;
    this._zoom = 1;
    this._layer = 0;
    this._colors = {};
    this._fingers = new Map();
    this._start();
    canvas.addEventListener("webglcontextlost", (e) => e.preventDefault());
    canvas.addEventListener("webglcontextrestored", () => {
      this._start();
      if (this._lines) this.show(this._lines);
    });
    canvas.addEventListener("pointerdown", (e) => {
      canvas.setPointerCapture(e.pointerId);
      this._fingers.set(e.pointerId, [e.clientX, e.clientY]);
    });
    canvas.addEventListener("pointermove", (e) => this._drag(e));
    for (const end of ["pointerup", "pointercancel"]) canvas.addEventListener(end, (e) => this._fingers.delete(e.pointerId));
    // Two fingers are for the print, one that goes up or down is for the page
    canvas.addEventListener("touchmove", (e) => e.touches.length > 1 && e.preventDefault(), { passive: false });
    canvas.addEventListener(
      "wheel",
      (e) => {
        // The wheel alone goes on scrolling the page
        if (!e.ctrlKey && !e.metaKey && document.activeElement !== canvas && canvas.getRootNode().activeElement !== canvas) return;
        e.preventDefault();
        this.zoom(Math.exp(-e.deltaY / 500));
      },
      { passive: false },
    );
    canvas.addEventListener("keydown", (e) => {
      const step = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1] }[e.key];
      if (step) this.turn(...step);
      else if (e.key === "+" || e.key === "-") this.zoom(e.key === "+" ? 1.2 : 1 / 1.2);
      else return;
      e.preventDefault();
    });
    canvas.addEventListener("dblclick", () => {
      this._turn = -0.6;
      this._tilt = 0.55;
      this._zoom = 1;
      this._soon();
    });
    this._sized = new ResizeObserver(() => this._soon());
    this._sized.observe(canvas);
  }

  close() {
    this._sized.disconnect();
    cancelAnimationFrame(this._frame);
    this._closed = true;
    this._gl.getExtension("WEBGL_lose_context")?.loseContext();
  }

  turn(around, over) {
    this._turn += around;
    this._tilt = Math.min(1.5, Math.max(0.03, this._tilt + over));
    this._soon();
  }

  zoom(by) {
    this._zoom = Math.min(12, Math.max(0.5, this._zoom * by));
    this._soon();
  }

  _drag(event) {
    const before = this._fingers.get(event.pointerId);
    if (!before) return;
    const now = [event.clientX, event.clientY];
    if (this._fingers.size === 1) this.turn((now[0] - before[0]) / 130, (now[1] - before[1]) / 160);
    else {
      const other = [...this._fingers].find(([id]) => id !== event.pointerId)[1];
      const gap = (one) => Math.hypot(one[0] - other[0], one[1] - other[1]) || 1;
      this.zoom(gap(now) / gap(before));
      this.turn((now[0] - before[0]) / 260, (now[1] - before[1]) / 320);
    }
    this._fingers.set(event.pointerId, now);
  }

  _start() {
    const gl = this._canvas.getContext("webgl2", { antialias: true, alpha: true, powerPreference: "low-power" });
    if (!gl) throw new Error("WebGL 2 is not available");
    this._gl = gl;
    const program = (...sources) => {
      const made = gl.createProgram();
      [gl.VERTEX_SHADER, gl.FRAGMENT_SHADER].forEach((type, i) => {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, sources[i]);
        gl.compileShader(shader);
        gl.attachShader(made, shader);
      });
      gl.linkProgram(made);
      if (!gl.getProgramParameter(made, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(gl.getProgramInfoLog(made) || "WebGL");
      return made;
    };
    this._bars = program(LINES_VERTEX, LINES_FRAGMENT);
    this._ground = program(PLATE_VERTEX, PLATE_FRAGMENT);
    // A bar without the faces nobody sees: its top and both its sides
    const face = (a, b, c, d) => [a, b, c, c, b, d].flat();
    const corners = [
      face([0, -1, 1, 0], [1, -1, 1, 0], [0, 1, 1, 0], [1, 1, 1, 0]),
      face([0, -1, 0, 1], [1, -1, 0, 1], [0, -1, 1, 1], [1, -1, 1, 1]),
      face([0, 1, 0, 1], [1, 1, 0, 1], [0, 1, 1, 1], [1, 1, 1, 1]),
    ].flat();
    this._corners = this._buffer(new Int8Array(corners));
    this._square = this._buffer(new Int8Array([0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 1, 0, 0]));
    this._heights = gl.createTexture();
  }

  _buffer(data) {
    const gl = this._gl;
    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    return buffer;
  }

  /** Show what readLines returned. */
  show(lines) {
    const gl = this._gl;
    for (const old of [this._shell, this._inside]) if (old) gl.deleteBuffer(old);
    this._lines = lines;
    this._shell = this._buffer(lines.shell.data);
    this._inside = this._buffer(lines.inside.data);
    const rows = Math.ceil(lines.layers.length / 1024);
    const heights = new Float32Array(rows * 1024 * 2);
    lines.layers.forEach(([z, height], i) => heights.set([z, height * lines.every], i * 2));
    gl.bindTexture(gl.TEXTURE_2D, this._heights);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RG32F, 1024, rows, 0, gl.RG, gl.FLOAT, heights);
    for (const filter of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, filter, gl.NEAREST);
    this._soon();
  }

  get layers() {
    return this._lines?.layers.length ?? 0;
  }

  /** How high a number of layers is, in mm. */
  height(layers) {
    return this._lines?.layers[layers - 1]?.[0] ?? 0;
  }

  /** How many layers are printed. */
  set layer(layer) {
    if (layer === this._layer) return;
    this._layer = layer;
    this._soon();
  }

  /** The colour of each tool. */
  set colors(colors) {
    this._colors = colors;
    this._soon();
  }

  _soon() {
    if (this._frame || this._closed) return;
    this._frame = requestAnimationFrame(() => {
      this._frame = 0;
      this._draw();
    });
  }

  _view(width, height) {
    const { box, height: high } = this._lines;
    const middle = [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2, high / 2];
    const size = Math.max(Math.hypot(box[2] - box[0], box[3] - box[1], high), 20) / 2;
    const open = 0.32; // half the angle of view, upright
    const narrow = Math.min(1, width / height);
    const far = (size * 0.88) / Math.sin(open) / narrow / this._zoom;
    const [ct, st, cv, sv] = [Math.cos(this._turn), Math.sin(this._turn), Math.cos(this._tilt), Math.sin(this._tilt)];
    // Looks from the front of the printer, turned around its middle
    const right = [ct, st, 0];
    const back = [st * cv, -ct * cv, sv];
    const up = [-st * sv, ct * sv, cv];
    const dot = (a) => -(a[0] * middle[0] + a[1] * middle[1] + a[2] * middle[2]);
    const look = [right, up, back].map((axis) => [...axis, dot(axis)]);
    look[2][3] -= far;
    const near = Math.max(far - size * 1.5, far * 0.02);
    const end = far + PLATE * 2;
    const f = 1 / Math.tan(open);
    const turned = new Float32Array(16);
    look.forEach((row, r) => row.forEach((value, c) => (turned[c * 4 + r] = value)));
    turned[15] = 1;
    return times([(f * height) / width, 0, 0, 0, 0, f, 0, 0, 0, 0, (end + near) / (near - end), -1, 0, 0, (2 * end * near) / (near - end), 0], turned);
  }

  _some(part, buffer, from, to) {
    const gl = this._gl;
    const [first, last] = [part.ends[from], part.ends[to]];
    if (last <= first) return;
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.vertexAttribPointer(1, 4, gl.SHORT, false, 12, first * 12);
    gl.vertexAttribIPointer(2, 2, gl.UNSIGNED_SHORT, 12, first * 12 + 8);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 18, last - first);
  }

  _draw() {
    const { _gl: gl, _canvas: canvas, _lines: lines } = this;
    if (!lines || gl.isContextLost()) return;
    const sharp = Math.min(window.devicePixelRatio || 1, 2);
    const [width, height] = [Math.round(canvas.clientWidth * sharp), Math.round(canvas.clientHeight * sharp)];
    if (!width || !height) return;
    if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
    gl.viewport(0, 0, width, height);
    gl.clearColor(0, 0, 0, 0);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const view = this._view(width, height);

    gl.useProgram(this._ground);
    gl.uniformMatrix4fv(gl.getUniformLocation(this._ground, "view"), false, view);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribDivisor(0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, this._square);
    gl.vertexAttribPointer(0, 4, gl.BYTE, false, 0, 0);
    gl.enable(gl.POLYGON_OFFSET_FILL);
    gl.polygonOffset(1, 1);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.disable(gl.POLYGON_OFFSET_FILL);

    const at = (name) => gl.getUniformLocation(this._bars, name);
    const all = lines.layers.length;
    const done = Math.min(all, Math.max(0, this._layer));
    gl.useProgram(this._bars);
    gl.uniformMatrix4fv(at("view"), false, view);
    gl.uniform2f(at("unit"), lines.unit, 0);
    gl.uniform1i(at("layer"), done - 1);
    gl.uniform1i(at("layers"), 0);
    gl.uniform1f(at("mark"), done < all ? 1 : 0);
    gl.uniform3fv(at("colors"), Array.from({ length: TOOLS }, (_, tool) => visible(this._colors[tool])).flat());
    gl.bindTexture(gl.TEXTURE_2D, this._heights);
    gl.bindBuffer(gl.ARRAY_BUFFER, this._corners);
    gl.vertexAttribPointer(0, 4, gl.BYTE, false, 0, 0);
    for (const place of [1, 2]) {
      gl.enableVertexAttribArray(place);
      gl.vertexAttribDivisor(place, 1);
    }
    gl.uniform1f(at("ghost"), 0);
    this._some(lines.shell, this._shell, 0, done);
    this._some(lines.inside, this._inside, Math.max(0, done - INSIDE), done);
    if (done < all) {
      // Its depth first, so that only its nearest side shows
      gl.uniform1f(at("ghost"), 0.16);
      gl.colorMask(false, false, false, false);
      this._some(lines.shell, this._shell, done, all);
      gl.colorMask(true, true, true, true);
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      this._some(lines.shell, this._shell, done, all);
      gl.disable(gl.BLEND);
    }
    for (const place of [1, 2]) gl.disableVertexAttribArray(place);
  }
}
