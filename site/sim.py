"""Builds the public demo of Gabriel's crossbow latch simulator.

    python3 site/sim.py   ->  docs/sim/crossbow-latch.html

Source: site/sim/PX2_Nut_Latch_Bench.html (the full tool, as Gabriel uses it). The demo keeps the
simulation, the transport controls, the live readouts, the map and the tests, and hides editing,
configurations, parameters, notes and exports. It always opens on the configuration with the real
sear, trigger and bushings, and never reads or writes the visitor's browser storage."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "site/sim/PX2_Nut_Latch_Bench.html").read_text(encoding="utf-8")


def rep(a, b):
    global src
    assert src.count(a) == 1, a[:70]
    src = src.replace(a, b)


# no Google Fonts: the site's own font, self-hosted
rep('<link rel="preconnect" href="https://fonts.googleapis.com">\n', '')
rep('<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">',
    '<link rel="icon" href="../favicon.svg" type="image/svg+xml">\n'
    '<style>@font-face { font-family: "Atkinson Next"; src: url("../assets/fonts/atkinson-next.woff2") format("woff2"); font-weight: 200 800; font-display: swap; }</style>')
rep('--sans: "IBM Plex Sans", "Segoe UI", system-ui, sans-serif;', '--sans: "Atkinson Next", "Segoe UI", system-ui, sans-serif;')
rep('<title>PX2 Nut Latch Bench</title>', '<title>Crossbow latch simulator, Gabriel Ghanem</title>\n'
    '<meta name="description" content="Interactive 2D simulator of the latch on Gabriel Ghanem\'s reverse-draw crossbow: cock, return and fire the mechanism, and run the tolerance tests.">')

# header: a title and a way back to the portfolio instead of the configuration tools
rep('  <h1>PX2 Nut Latch Bench</h1>', '  <h1>Crossbow latch simulator</h1>\n'
    '  <p class="demo-intro">I wrote this to design the latch of my reverse-draw crossbow without going back into CAD for every idea. '
    'Press <b>Play full cycle</b>, or drag the green slider plate.</p>\n'
    '  <a class="demo-back" href="../#crossbow">Back to the portfolio</a>')

# demo store: one configuration (real sear, trigger, bushings), nothing read from or written to storage
rep("  try { store = JSON.parse(localStorage.getItem(STORE_KEY)); } catch (e) { store = null; }",
    "  store = { configs: [step2()], active: 0, v: 2 };  // public demo: always the real-parts configuration")
rep("  function save() { try { localStorage.setItem(STORE_KEY, JSON.stringify(store)); } catch (e) { /* storage unavailable */ } }",
    "  function save() { /* public demo: nothing is stored */ }")

# hide what belongs to the design tool, not the demo
rep('</style>\n</head>', '''/* public demo */
header .cfg, .seg[aria-label="Mode"], #edit-tools, #b-all { display: none !important; }
aside section:has(#params), aside section:has(#notes), aside section:has(#cfg-copy) { display: none; }
.tools .hint { font-size: 0; } .tools .hint::after { content: "Drag the green plate to move the slider, drag empty space to pan, wheel or pinch to zoom."; font-size: 12px; }
.demo-intro { margin: 0; color: var(--muted); flex: 1 1 320px; }
.demo-back { margin-left: auto; color: var(--accent); font-weight: 500; }
</style>
</head>''')

out = ROOT / "docs/sim/crossbow-latch.html"
out.parent.mkdir(exist_ok=True)
out.write_text(src, encoding="utf-8")
print("wrote", out.relative_to(ROOT))
