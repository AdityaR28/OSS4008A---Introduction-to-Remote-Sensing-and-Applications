"""Python-rendered workspace, chat and map panes."""

from datetime import date
from html import escape
import re
from urllib.parse import urlencode, urlsplit

from explorer_browser import CHAT_VIEW_SCRIPT, WORKSPACE_PANEL_SCRIPT, WORKSPACE_SCRIPT, python_bridge
from disaster_search import CATALOG, CATEGORIES, hazard_type, tokens
from imagery_catalog import IMAGERY

# Each case uses the original interactive export and its separate methods page.
MAPS = {
    "canada": ("Canada", "National satellite comparison", "index.html?embed=1", "index.html"),
    "wildfire": (
        "Wildfire", "McDougall Creek · 2023",
        "case-studies/maps/wildfire-mcdougall-2023_map.html", "case-studies/index.html",
    ),
    "flood": (
        "Flood", "Lower Fraser · 2021",
        "case-studies/maps/flood-lower-fraser-2021-satellite-v2_map.html", "case-studies/flood.html",
    ),
    "earthquake": (
        "Earthquake", "Hubbard Glacier · 2025",
        "case-studies/maps/satellite-earthquake-hubbard-2025_map.html", "case-studies/earthquake.html",
    ),
    "tornado": (
        "Tornado", "Law Lake · 2025",
        "case-studies/maps/tornado-law-lake-2025-satellite-v2_map.html", "case-studies/tornado.html",
    ),
}
PROMPTS = (
    "Show me before and after the 2024 Jasper wildfire",
    "Show me wildfires on the map",
    "What did the Lower Fraser flood map show?",
    "How do I compare two dates?",
)
ICONS = {
    "terrain": '<path d="M2 18 8.5 7l4 7 2.7-4.5L22 18H2Z"/><path d="m6 11 2.5 2L11 11m6-6h3m-1.5-1.5v3"/>',
    "sparkle": '<path d="M12 2.5 14.3 9.7 21.5 12l-7.2 2.3-2.3 7.2-2.3-7.2L2.5 12l7.2-2.3L12 2.5Z"/>',
    "map": '<path d="M3 6.5 9 4l6 2.5L21 4v13.5L15 20l-6-2.5L3 20zM9 4v13.5m6-11V20"/>',
    "send": '<path d="m21 3-6.5 18-4-7.5L3 9.5 21 3Zm0 0L10.5 13.5"/>',
    "add": '<path d="M6 12h12m-6-6v12"/>',
    "document": '<path d="M7 3h7l4 4v14H6V3h1Zm7 0v5h4M9 12h6m-6 4h6"/>',
    "panel": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M14.5 5v14M17 9h1.5M17 12h1.5"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18M5 6h14M5 18h14"/>',
    "wildfire": '<path d="M12 2.5c1.2 2.8 4.8 4.8 4.8 9.2a4.8 4.8 0 0 1-9.6 0c0-1.6.7-3.1 1.6-4.2.1 1.5 1 2.4 2.1 2.4-.7-2.2-.3-5.1 1.1-7.4Z"/><path d="M12 14.5c1.1 0 2 .9 2 2a2 2 0 1 1-4 0c0-1.1.9-2 2-2Z"/>',
    "flood": '<path d="M12 3.2c-2.6 3.5-5.5 6.4-5.5 9.6a5.5 5.5 0 0 0 11 0c0-3.2-2.9-6.1-5.5-9.6Z"/><path d="M4 19.2c1.8 0 2.5-1.2 4-1.2s2.2 1.2 4 1.2 2.5-1.2 4-1.2 2.2 1.2 4 1.2"/>',
    "earthquake": '<path d="M2.5 13h4l2.2-6 3.1 11.5 2.7-8.5 1.9 3h5.1"/>',
    "tornado": '<path d="M4 5h16M6 9h12M8.5 13h8M10.5 17h4.5M12 20.5h1.5"/>',
}


def icon(name):
    return (
        '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor"'
        f' stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>'
    )


BASE_STYLE = """
:root {
  font-family: "Segoe UI", system-ui, sans-serif;
  color: #f2f4f7;
  background: #101214;
  font-size: 16px;
  --accent: #8fc4ff;
  --muted: #aab2bc;
  --line: #30353d;
  --paper: #15181c;
  --raised: #21252b;
  --text: #eef1f5;
  color-scheme: dark;
}
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; }
button, input { font: inherit; }
button, a { -webkit-tap-highlight-color: transparent; }
a { color: inherit; }
button { cursor: pointer; }
a:focus-visible, button:focus-visible, input:focus-visible {
  outline: 2px solid #8fc4ff;
  outline-offset: 3px;
}
svg { width: 1.125rem; height: 1.125rem; flex: none; vertical-align: middle; }
.skip {
  position: fixed; z-index: 10; top: .6rem; left: .6rem; padding: .65rem 1rem;
  background: #c4dfff; color: #161b23; border-radius: .4rem;
  transform: translateY(-160%);
}
.skip:focus { transform: none; }
"""

WORKSPACE_STYLE = """
body {
  height: 100dvh; display: grid; grid-template-rows: auto minmax(0, 1fr);
  background: #101214;
}
.topbar {
  min-height: 3.6rem; padding: .46rem 1rem; display: flex; align-items: center;
  justify-content: space-between; gap: .85rem; border-bottom: 1px solid #343941;
  background: #14171b; color: #f2f4f7;
}
.brand, .brand-copy { display: flex; align-items: center; gap: .75rem; }
.brand-mark {
  width: 2.15rem; height: 2.15rem; display: grid; place-items: center;
  border-radius: .55rem; background: #252e3a; color: #9ecaff;
  border: 1px solid #3b4c62;
}
.brand-mark svg { width: 1.6rem; height: 1.6rem; }
.brand-copy { gap: .72rem; }
.brand h1 { font-size: 1.175rem; line-height: 1.2; letter-spacing: -.035em; margin: 0; }
.brand small { color: #aab2bc; font-size: .8125rem; border-left: 1px solid #343941; padding-left: .72rem; }
.top-links { display: flex; align-items: center; gap: .6rem; }
.top-links a, .assistant-switch {
  display: flex; align-items: center; gap: .4rem; font-size: .875rem;
  border: 1px solid #373d46; color: #dbe2ea; border-radius: .45rem;
  text-decoration: none; padding: .46rem .68rem; white-space: nowrap; background: var(--raised);
}
.top-links a:hover, .assistant-switch:hover { background: #282e37; }
.assistant-switch { cursor: pointer; }
#toggle-assistant {
  position: absolute; width: 1px; height: 1px; margin: -1px;
  clip-path: inset(50%); overflow: hidden;
}
#toggle-assistant:checked + .assistant-switch { color: #c4dfff; background: #263548; border-color: #496584; }
#toggle-assistant:focus-visible + .assistant-switch { outline: 2px solid #8fc4ff; outline-offset: 3px; }
.workspace {
  position: relative; display: grid; grid-template-columns: minmax(0, 1fr) clamp(18.5rem, 23vw, 24rem);
  min-width: 0; min-height: 0; background: #101214;
}
body:has(#toggle-assistant:not(:checked)) .workspace { grid-template-columns: minmax(0, 1fr); }
.workspace section, .workspace main { min-width: 0; min-height: 0; }
iframe { display: block; width: 100%; height: 100%; border: 0; }
#assistant-panel { background: var(--paper); border-left: 1px solid #343941; }
body:has(#toggle-assistant:not(:checked)) #assistant-panel { display: none; }
#map-panel { background: #111418; }
.lang-toggle {
  display: inline-flex; align-items: center; gap: 4px; padding: .38rem .58rem;
  border-radius: .45rem; background: var(--raised); border: 1px solid #373d46;
  font-size: .78rem; font-weight: 700; color: #aab2bc;
}
.lang-toggle:hover { background: #282e37; border-color: #5b6d85; }
.lang-opt { padding: 1px 4px; border-radius: 4px; }
.lang-opt.active { color: #ffffff; background: #2b3c54; }
@media (max-width: 1100px) {
  .workspace { grid-template-columns: minmax(0, 1fr); }
  #assistant-panel {
    position: absolute; z-index: 4; top: .55rem; right: .55rem; bottom: .55rem;
    width: min(24rem, calc(100% - 1.1rem)); border: 1px solid #47515e; border-radius: .75rem;
    overflow: hidden; box-shadow: 0 14px 42px #000b;
  }
  .workspace:not([data-assistant-ready]) #assistant-panel { display: none; }
}
@media (max-width: 620px) {
  .topbar { padding-inline: .65rem; }
  .brand small, .top-links .full-explorer { display: none; }
  .top-links { gap: .3rem; }
}
@media (max-width: 350px) {
  .brand { gap: .45rem; }
  .brand h1 { font-size: 1rem; }
  .brand-mark { width: 2rem; height: 2rem; }
}
"""

CHAT_STYLE = """
body { height: 100dvh; color: #e8ecf0; background: var(--paper); }
.chat {
  display: grid; height: 100%; grid-template-rows: auto minmax(0, 1fr) auto;
}
.chat-head {
  display: flex; align-items: center; gap: .66rem; padding: .75rem .9rem;
  border-bottom: 1px solid var(--line); background: #191c20;
}
.assistant-icon {
  color: #a6cefa; background: #252d38; border: 1px solid #364456;
  width: 2.25rem; height: 2.25rem; display: grid; place-items: center;
  border-radius: .65rem; flex: none;
}
.chat-label { flex: 1; min-width: 0; }
.chat-head h1 { font-size: 1rem; line-height: 1.25; letter-spacing: -.025em; margin: 0; }
.mode { display: block; color: var(--muted); font-size: .8125rem; margin-top: .12rem; }
.new-chat {
  border: 1px solid #383e47; background: #21252b; color: #d9dfe8;
  border-radius: .42rem; display: flex; align-items: center; gap: .25rem;
  font-size: .8125rem; padding: .42rem .5rem; white-space: nowrap;
}
.new-chat:hover { background: #2b313a; }
.chat-log {
  overflow-y: auto; min-height: 0; padding: 1.1rem .9rem .85rem;
  scrollbar-width: thin; scrollbar-color: #555d69 transparent;
}
.welcome h2 { font-size: clamp(1.42rem, 7.1vw, 1.85rem); letter-spacing: -.048em; margin: .05rem 0 .45rem; }
.welcome p { font-size: 1rem; line-height: 1.52; margin: 0; color: #aab2bc; }
.starters { margin-top: 1.4rem; }
.starters h3 { font-size: .875rem; margin: 0 0 .55rem; color: #bec6d0; }
.starters button {
  width: 100%; display: flex; align-items: center; gap: .6rem; text-align: left;
  font-size: .9rem; line-height: 1.32; border: 1px solid #343941; border-radius: .57rem;
  background: #1e2329; color: #e0e6ed; padding: .68rem .72rem; margin-bottom: .4rem;
}
.starters button:hover { background: #242a32; border-color: #586d86; }
.prompt-dot { border-radius: 100%; width: .5rem; height: .5rem; flex: none; background: #8197b1; }
.prompt-0 { background: #ff7849; box-shadow: 0 0 8px #ff784999; }
.prompt-1 { background: #ff7849; box-shadow: 0 0 8px #ff784999; }
.prompt-2 { background: #38bdf8; box-shadow: 0 0 8px #38bdf899; }
.prompt-3 { background: #2dd4bf; box-shadow: 0 0 8px #2dd4bf99; }
.turn { margin-bottom: 1.15rem; }
.turn:last-of-type { margin-bottom: 0; }
.asked { display: flex; justify-content: flex-end; margin-bottom: .8rem; }
.asked p {
  max-width: 91%; margin: 0; border-radius: .75rem .75rem .15rem .75rem;
  background: #2a313b; padding: .55rem .72rem; color: #f0f4f9;
  line-height: 1.46; overflow-wrap: anywhere;
}
.reply-head { display: flex; gap: .4rem; align-items: center; color: #bbc6d3; font-size: .82rem; }
.reply-head svg { width: .95rem; height: .95rem; }
.reply-text { margin: .35rem 0 .6rem; line-height: 1.46; white-space: pre-wrap; overflow-wrap: anywhere; }
.source-links { margin: .65rem 0 0; padding: 0; list-style: none; display: grid; gap: .4rem; }
.source-links a {
  display: inline-flex; align-items: center; gap: .35rem; min-height: 1.8rem;
  color: #a9cefa; font-size: .825rem; line-height: 1.35; text-underline-offset: .19em;
}
.source-links a.map-action {
  padding: .48rem .65rem; border: 1px solid #3d4958; background: #252d37;
  border-radius: .45rem; text-decoration: none;
}
.source-links a.map-action:hover { background: #303c4b; }
.source-links a:hover { color: #d5e8ff; }
.chat-sources { margin: .35rem 0 0; }
.chat-sources summary {
  width: fit-content; padding: .2rem 0; cursor: pointer;
  color: #b3bfce; font-size: .8rem; font-weight: 600;
}
.chat-sources .source-links { margin: .25rem 0 0 .85rem; gap: .15rem; }
.comparison-result {
  padding: .72rem; margin: .55rem 0 .7rem; background: #1e232a;
  border: 1px solid #36414e; border-radius: .62rem;
}
.comparison-result h3 { margin: 0; font-size: .94rem; letter-spacing: -.01em; }
.comparison-result p { font-size: .85rem; line-height: 1.45; }
.comparison-result .dataset { color: #b4bec9; font-size: .82rem; margin: .24rem 0 .65rem; }
.comparison-dates { margin: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .4rem; }
.comparison-dates div { background: #15191f; border-radius: .36rem; padding: .36rem .45rem; }
.comparison-dates dt { font-size: .78rem; color: #aebac8; }
.comparison-dates dd { font-size: .875rem; font-weight: 650; margin: .15rem 0 0; }
.comparison-result a {
  display: inline-flex; gap: .4rem; align-items: center; color: #a9cefa;
  font-size: .85rem; font-weight: 650; text-underline-offset: .18em; margin-top: .65rem;
}
.composer { border-top: 1px solid var(--line); padding: .7rem .9rem .8rem; background: #171a1e; }
.composer label { display: block; margin: 0 0 .4rem; font-size: .875rem; font-weight: 650; }
.composer-row {
  min-height: 2.8rem; display: flex; align-items: center; gap: .3rem;
  border: 1px solid #3d4652; background: #111418; border-radius: .62rem; padding: .25rem;
}
.composer-row:focus-within { border-color: #8fc4ff; box-shadow: 0 0 0 2px #3e5775; }
.composer input {
  flex: 1; width: 100%; min-width: 0; border: 0; outline: 0; padding: .45rem .5rem;
  background: transparent; color: #f2f4f7; font-size: 1rem;
}
.composer input:focus-visible { outline: none; }
.composer input::placeholder { color: #a7afba; }
.composer .send-question {
  color: #142131; background: #95c7ff; border: 0; border-radius: .4rem;
  width: 2.25rem; height: 2.25rem; display: grid; place-items: center; flex: none;
}
.composer .send-question:hover { background: #b6d9ff; }
.view-prompts:not([hidden]) { display: flex; flex-wrap: wrap; gap: .35rem; margin-top: .5rem; }
.view-prompts button {
  background: #212731; color: #d3e4f9; border: 1px solid #3a4657;
  padding: .32rem .5rem; min-height: 1.8rem; border-radius: .35rem; font-size: .75rem;
}
.view-prompts button:hover { background: #2e3d50; border-color: #607c9c; }
.composer p { color: #aab2bc; font-size: .78rem; line-height: 1.4; margin: .45rem 0 0; }
.feedback {
  color: #ffd3c7; font-size: .9rem; border: 1px solid #714739;
  border-radius: .45rem; padding: .6rem .7rem; margin: .6rem 0 0; background: #322420;
}
#latest { height: 1px; }
.thinking-bubble {
  display: inline-flex; align-items: center; gap: .45rem;
  margin-top: .45rem; padding: .5rem .72rem; border-radius: .65rem;
  background: #1d232c; border: 1px solid #354152; color: #b7c5d8; font-size: .82rem;
}
.thinking-dots { display: inline-flex; gap: 4px; align-items: center; }
.thinking-dots i {
  display: inline-block; width: 6px; height: 6px; border-radius: 50%;
  background: #8fc4ff; animation: chat-pulse 1.1s ease-in-out infinite;
}
.thinking-dots i:nth-child(2) { animation-delay: .18s; }
.thinking-dots i:nth-child(3) { animation-delay: .36s; }
@keyframes chat-pulse {
  0%, 80%, 100% { transform: scale(.65); opacity: .35; }
  40% { transform: scale(1.1); opacity: 1; }
}
@media (prefers-reduced-motion: reduce) {
  .thinking-dots i { animation: none !important; opacity: .8; }
}

"""

MAP_STYLE = """
body {
  height: 100dvh; display: grid; grid-template: auto minmax(0, 1fr) / minmax(0, 1fr);
  background: #101317; color: #eef1f5;
  overflow: hidden;
}
.map-top {
  position: relative; z-index: 1; border-bottom: 1px solid #30353d; background: #171a1e;
  padding: .43rem .75rem; display: flex; align-items: center; flex-wrap: wrap;
  justify-content: space-between; gap: .4rem .85rem;
}
.map-title { display: flex; align-items: center; gap: .55rem; min-width: 0; }
.map-title svg { color: #a7cefa; }
.map-top h1 { font-size: .95rem; line-height: 1.25; margin: 0; letter-spacing: -.015em; overflow-wrap: anywhere; }
.map-nav {
  display: flex; align-items: center; gap: .38rem; padding: .22rem;
  border-radius: 999px; background: #0f1217e0; border: 1px solid #3b4452;
  box-shadow: 0 4px 16px #0000004d; overflow-x: auto; scrollbar-width: none;
}
.map-nav::-webkit-scrollbar { display: none; }
.map-nav a {
  --hz: #8fc4ff; --sd: 0.8s;
  position: relative; overflow: hidden;
  display: inline-flex; align-items: center; gap: .38rem;
  color: #e4eaf3; font-size: .82rem; font-weight: 650; line-height: 1.2; white-space: nowrap;
  text-decoration: none; background: #1c222b; border: 1px solid #37404e; border-radius: 999px;
  padding: .4rem .78rem; transition: transform .15s, background .16s, border-color .16s, box-shadow .18s;
}
.map-nav a svg { width: .95rem; height: .95rem; color: var(--hz); flex: none; }
.map-nav a:hover {
  background: #242c38; border-color: color-mix(in srgb, var(--hz) 65%, #fff 12%); color: #fff;
  transform: translateY(-1px); box-shadow: 0 3px 12px color-mix(in srgb, var(--hz) 26%, transparent);
}
.map-nav a[aria-current] {
  background: color-mix(in srgb, var(--hz) 18%, #1a2029); border-color: var(--hz); color: #fff;
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--hz) 45%, transparent), 0 0 14px color-mix(in srgb, var(--hz) 32%, transparent);
}
.map-nav a::after {
  content: ''; position: absolute; top: -35%; bottom: -35%; left: -65%; width: 48%; pointer-events: none;
  background: linear-gradient(115deg, transparent 0%, rgba(255,255,255,0.04) 28%, rgba(255,255,255,0.34) 50%, rgba(255,255,255,0.04) 72%, transparent 100%);
  transform: translateX(-160%) skewX(-20deg); opacity: 0;
  animation: nav-sheen 0.85s cubic-bezier(0.22,1,0.36,1) var(--sd) 1 forwards;
}
.map-nav a:hover::after {
  animation: nav-sheen-hover 0.72s cubic-bezier(0.22,1,0.36,1) 0s 1 forwards;
}
@keyframes nav-sheen {
  0% { transform: translateX(-140%) skewX(-20deg); opacity: 0; }
  18% { opacity: 1; }
  100% { transform: translateX(460%) skewX(-20deg); opacity: 0; }
}
@keyframes nav-sheen-hover {
  0% { transform: translateX(-140%) skewX(-20deg); opacity: 0; }
  18% { opacity: 1; }
  100% { transform: translateX(460%) skewX(-20deg); opacity: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .map-nav a::after, .map-nav a:hover::after { animation: none !important; opacity: 0 !important; }
  .map-nav a { transition: none !important; }
}
.notes {
  color: #e0e6ee; font-size: .85rem; line-height: 1.25; white-space: nowrap;
  text-decoration: none; border: 1px solid #393f49; border-radius: .45rem; padding: .4rem .6rem;
}
.notes:hover { background: #252b34; }
.notes { display: inline-flex; align-items: center; gap: .32rem; color: #e0e6ee; border-color: #393f49; }
.notes svg { width: .95rem; height: .95rem; }
.satellite { border: 0; display: block; width: 100%; height: 100%; background: #111418; }
.catalog { width: 100%; border-top: 1px solid #343941; padding-top: .5rem; }
.catalog summary { cursor: pointer; font-weight: 650; padding: .15rem 0; }
.catalog summary small { font-weight: 400; color: #abb7c5; padding-left: .4rem; }
.catalog-tools { display: flex; align-items: baseline; flex-wrap: wrap; gap: .4rem; margin: .5rem 0; }
.catalog-tools label { color: #c1c9d4; font-size: .85rem; }
.catalog-tools input, .catalog-tools button { font: inherit; font-size: .85rem; padding: .32rem .55rem; border: 1px solid #4a5461; border-radius: .35rem; background: #1d2229; color: var(--text); }
.catalog-tools input { min-width: 0; width: min(16rem, 46vw); }
.catalog-tools button:hover { background: #303b49; }
.event-list { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,19rem),1fr)); gap: 1px;
  max-height: min(26dvh, 15rem); overflow-y: auto; background: #363c45; border-radius: .35rem; }
.event-list button { display: grid; grid-template-columns: 6rem 1fr auto; align-items: baseline;
  gap: .5rem; font: inherit; color: #e7ecf4; text-align: left; background: #1a1f26; padding: .58rem .65rem; border: 0; cursor: pointer; }
.event-list button:hover, .event-list button:focus-visible { background: #2c3745; }
.event-list button:focus-visible { outline-offset: -2px; }
.event-list time { font-size: .8rem; font-variant-numeric: tabular-nums; color: #aeb9c6; }
.event-list .arrow { color: #8fc4ff; }
.catalog p { margin: .4rem 0; font-size: .82rem; color: #b1bcc9; }
.historical { max-width: 50rem; padding: 1.35rem; overflow: auto; line-height: 1.5; }
@media (max-width: 735px) {
  .map-top { padding: .6rem .65rem .45rem; }
  .map-nav { width: 100%; }
  .map-nav a { padding-inline: .42rem; }
}
"""

# The supplied map already supports opening and closing its controls on mobile.
# Use that same layout in the workspace so the map can occupy the entire pane.
EMBED_STYLE = """
.top-header, .event-picker, .assistant-drawer { display: none !important; }
.app-shell { display: block; height: 100dvh !important; }
.map-workspace { height: 100dvh; }
.sidebar {
  position: absolute; left: 0; top: 0; bottom: 0; width: min(280px, 82vw);
  visibility: hidden; transform: translateX(-100%); z-index: 2000;
}
.sidebar.open { visibility: visible; transform: none; }
@media (min-width: 750px) {
  .app-shell:has(.sidebar.open) { padding-left: min(280px,32vw); }
  .app-shell .sidebar { width: min(280px,32vw); }
  .app-shell:has(.sidebar.open) .map-mobile-button { visibility: hidden; }
}
.mobile-only { display: block; }
.brand .mobile-only { margin-left: auto; background: none; color: #c3cbd5; font-size: 23px; }
.map-mobile-button {
  top: 15px; left: 16px;
}
.app-shell { --map-top-inset: 0px; }
.app-shell:not(:has(.sidebar.open)) { --map-top-inset: 40px; }
.map-heading { top: calc(16px + var(--map-top-inset)); left: 16px; bottom: auto; }
.period-tag { top: calc(59px + var(--map-top-inset)); }
.tag-a { left: 16px; }
#toast { left: 16px; right: 16px; width: fit-content; max-width: calc(100vw - 32px); }
@media (max-width: 749px) {
  .app-shell { --map-top-inset: 40px; }
  .map-mobile-button, .map-heading, .tag-a { left: 12px; }
  .map-mobile-button { top: 12px; }
}
"""

COMPARISON_MAP_STYLE = """
.observation-status { display: none !important; }
.observation-status.error { color: #ffe0cb; border-color: #ffc29a66; }
.map-workspace:has(.observation-status.error) .period-tag span { text-decoration: dotted underline; }
@media (max-width: 749px) {
  .observation-status { left: 12px; }
}
"""


def document(title, content, style, browser_script=""):
    body = "<body>"
    bridge = python_bridge(browser_script) + '<script>brython({debug:0})</script>' if browser_script else ""
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<link rel="icon" href="favicon.svg" type="image/svg+xml">'
        f'<title>{escape(title)}</title><style>{BASE_STYLE}{style}</style></head>'
        f'{body}{content}{bridge}</body></html>'
    )


def workspace_page(session_id):
    chat_url = escape("chat?" + urlencode({"session": session_id}), quote=True)
    map_url = escape("map?" + urlencode({"session": session_id}), quote=True)
    content = f"""
<a class="skip" href="#map-panel">Skip to the satellite map</a>
<header class="topbar">
  <div class="brand">
    <span class="brand-mark">{icon("terrain")}</span>
    <div class="brand-copy"><h1>Canada Explorer</h1><small>Canadian Disasters Monitor</small></div>
  </div>
  <nav class="top-links" aria-label="Workspace shortcuts">
    <button type="button" id="ws-lang-toggle" class="lang-toggle" title="English / Français"><span class="lang-opt active" data-lo="en">EN</span><span>|</span><span class="lang-opt" data-lo="fr">FR</span></button>
    <a class="full-explorer" href="index.html" target="_blank" rel="noopener">{icon("map")} Full explorer</a>
    <input id="toggle-assistant" type="checkbox" role="switch" aria-controls="assistant-panel" checked>
    <label class="assistant-switch" for="toggle-assistant">{icon("panel")} Assistant</label>
  </nav>
</header>
<div id="explorer-workspace" class="workspace">
  <main id="map-panel" tabindex="-1" aria-label="Satellite map">
    <iframe id="map-view" title="Satellite map workspace" src="{map_url}" name="map-view" allowfullscreen></iframe>
  </main>
  <section id="assistant-panel" aria-label="Explorer assistant">
    <iframe id="assistant-chat" name="assistant-chat" title="Explorer assistant chat" src="{chat_url}"></iframe>
  </section>
</div>"""
    script = WORKSPACE_SCRIPT + "\n\n" + WORKSPACE_PANEL_SCRIPT
    return document("Canada Explorer | Canadian Disasters Monitor", content + "<script>(function(){var l='en';try{if(localStorage.getItem('canada_explorer_lang')==='fr')l='fr';}catch(e){}function apply(n){l=n==='fr'?'fr':'en';try{localStorage.setItem('canada_explorer_lang',l);}catch(e){}document.documentElement.lang=l;document.querySelectorAll('[data-lo]').forEach(function(el){el.classList.toggle('active',el.getAttribute('data-lo')===l);});}apply(l);var b=document.getElementById('ws-lang-toggle');if(b)b.addEventListener('click',function(){apply(l==='en'?'fr':'en');});})();</script>", WORKSPACE_STYLE, script)


def map_view_url(view, session_id, comparison_id=""):
    query = {"view": view, "session": session_id}
    if comparison_id:
        query["comparison"] = comparison_id
    return escape("map?" + urlencode(query), quote=True)


def catalog_panel(view, session_id, token, colab, query):
    rows = [row for row in CATALOG.values() if row.category == view]
    terms = set(tokens(query))
    matches = [row for row in rows if terms <= set(tokens(row.event.date + " " + row.event.title + " " + row.event.place))]
    buttons = []
    for row in matches:
        event = row.event
        day = date.fromisoformat(event.date)
        name = event.title if event.pattern else event.place
        label = "Event record" if event.date < "2000-02-24" else "Compare"
        buttons.append(f'<button type="submit" name="event" value="{escape(row.id)}" aria-label="{label} {escape(name)} on {day}">'
                       f'<time datetime="{day}">{day:%d %b %Y}</time><span>{escape(name)}</span>'
                       f'<span class="arrow" aria-hidden="true">↗</span></button>')
    count = f"{len(matches)} of {len(rows)}" if terms else str(len(rows))
    listing = "".join(buttons) or "<p>No matching records. Try another place or year.</p>"
    hidden = f'<input type="hidden" name="session" value="{escape(session_id)}">'
    return f"""<details class="catalog" open><summary>{view.capitalize()} events <small>{count} · newest first</small></summary>
<form class="catalog-tools" action="map" method="get">{hidden}<input type="hidden" name="view" value="{view}">
<label for="event-filter">Place or year</label><input id="event-filter" type="search" name="filter" maxlength="100" value="{escape(query)}">
<button type="submit">Filter</button></form>
<form action="event" method="get">{hidden}
<input type="hidden" name="catalog_token" value="{escape(token)}"><div class="event-list">{listing}</div></form>
<p>Choose an event to open its comparison. The assistant provides the history for earlier records.</p></details>"""


def map_page(view, session_id, comparison_id="", comparison=None, catalog_token="", colab=False, query="", selection="", historical=None):
    name, title, map_url, notes_url = MAPS[view]
    if view == "canada":
        map_url += "&" + urlencode({"session": session_id})
        if comparison:
            map_url += "&" + urlencode({"comparison": comparison_id})
            title = comparison["title"]
            name = "Event comparison"
    links = []
    haz_meta = {
        "canada": ("#8fc4ff", "globe", "0.8s"),
        "wildfire": ("#ff7849", "wildfire", "0.94s"),
        "flood": ("#38bdf8", "flood", "1.08s"),
        "earthquake": ("#c084fc", "earthquake", "1.22s"),
        "tornado": ("#2dd4bf", "tornado", "1.36s"),
    }
    for key, (label, *_rest) in MAPS.items():
        current = ' aria-current="page"' if key == view and not comparison else ""
        hz, ic, sd = haz_meta.get(key, ("#8fc4ff", "globe", "0.8s"))
        links.append(f'<a href="{map_view_url(key, session_id)}"{current} style="--hz:{hz};--sd:{sd}">{icon(ic)}<span>{escape(label)}</span></a>')
    if comparison:
        links.insert(0, f'<a href="{map_view_url(view, session_id, comparison_id)}" aria-current="page" style="--hz:#8fc4ff;--sd:0.72s">{icon("map")}<span>Comparison</span></a>')
    notes = (
        f'<a class="notes" href="{notes_url}" target="_blank" rel="noopener">'
        f'{icon("document")} Case notes</a>'
        if view != "canada" else ""
    )
    marker = (f'<a hidden id="catalog-selection" data-key="{escape(selection)}" href="chat?{escape(urlencode({"session":session_id,"selection":selection}))}#latest"></a>' if selection else "")
    if historical:
        title = historical.title
        map_body = ('<section class="historical"><h2>Satellite imagery unavailable</h2>'
                    '<p>This event predates the satellite archive, which begins on February 24, 2000. '
                    'See the Explorer assistant for its history and sources.</p></section>')
    else:
        map_body = (f'<iframe class="satellite" src="{escape(map_url, quote=True)}" '
                    f'title="{escape(name)} interactive satellite map" allowfullscreen></iframe>')
    content = f"""
<header class="map-top">
  <div class="map-title">{icon("map")}<h1>{escape(title)}</h1></div>
  <nav class="map-nav" aria-label="Map views">{"".join(links)}</nav>
  {notes}
  {catalog_panel(view, session_id, catalog_token, colab, query) if view != "canada" and not historical else ""}{marker}
</header>
{map_body}"""
    return document(title, content, MAP_STYLE)


def embedded_explorer(original, comparison=None):
    embedded = original.replace("</head>", f"<style>{EMBED_STYLE}</style></head>", 1)
    return comparison_explorer(embedded, comparison) if comparison else embedded


def comparison_explorer(embedded, plan):
    """Prefill the map controls and pass the validated comparison to the map runtime."""
    dataset = plan["dataset"]

    def select_option(match):
        value = match["value"]
        attrs = re.sub(r'\s+selected\b', '', match["attrs"])
        return f'<option value="{value}"{" selected" if value == dataset else ""}{attrs}>'

    embedded = re.sub(r'<option value="(?P<value>[\w-]+)"(?P<attrs>[^>]*)>',
                      lambda match: select_option(match) if match["value"] in IMAGERY else match[0], embedded)
    for key, field, default in (("a", "before", "2023-07-15"), ("b", "after", "2023-08-15")):
        embedded = embedded.replace(
            f'id="date-{key}" type="date" value="{default}"',
            f'id="date-{key}" type="date" value="{escape(plan[field], quote=True)}"', 1,
        )
    # The reusable map runtime updates this element throughout an imagery request.
    old_status = '<div id="status" class="status" role="status" aria-live="polite">Connecting to NASA imagery…</div>'
    map_status = (
        '<div id="status" class="status observation-status" role="status" aria-live="polite">'
        'Preparing the requested imagery…</div>'
    )
    legend = '<div id="imagery-legend" class="map-legend">'
    if old_status in embedded and legend in embedded:
        embedded = embedded.replace(old_status, "", 1).replace(legend, map_status + legend, 1)
    embedded = (
        embedded.replace("</head>", f"<style>{COMPARISON_MAP_STYLE}</style></head>", 1)
        .replace("CANADA-WIDE EXPLORATION</span><b>13 provinces &amp; territories</b>",
                 f"{escape(plan['place'])}</span>", 1)
        .replace('id="map-date-a">15 JUL 2023', 'id="map-date-a">Pending', 1)
        .replace('id="map-date-b">15 AUG 2023', 'id="map-date-b">Pending', 1)
    )
    settings = {key: plan[key] for key in ("place", "lat", "lon", "mode", "before", "after", "dataset")}
    settings["event-date"] = plan.get("event_date") or ""
    if not plan.get("scenes") and plan.get("cloud_note"):
        settings["cloud-note"] = plan["cloud_note"]
    for field in ("before", "after"):
        if target := plan.get("imagery_targets", {}).get(field):
            settings[f"target-{field}"] = target
    if locked_dates := plan.get("locked_dates"):
        settings["locked-dates"] = ",".join(locked_dates)
    category = plan.get("category") or hazard_type(plan["title"])
    if category in CATEGORIES:
        settings["category"] = category
    for period, scene in plan.get("scenes", {}).items():
        if period in ("a", "b"):
            settings[f"scene-{period}"] = scene
    attrs = " ".join(f'data-{key}="{escape(str(value), quote=True)}"' for key, value in settings.items())
    return embedded.replace("</body>", f'<span id="comparison-settings" {attrs} hidden></span></body>', 1)


def answer_paragraphs(answer):
    return "".join(f'<p class="reply-text">{escape(part)}</p>' for part in answer.split("\n\n") if part)


def source_links(sources, session_id):
    """Route known project links into the map pane and escape all source text."""
    links = []
    displayed_maps = set()
    for source in sources:
        href = source["href"]
        path = href.removeprefix("/")
        label = escape(source["label"])
        view = next(
            (key for key, (_, _, map_url, notes_url) in MAPS.items()
             if path in (map_url.split("?")[0], notes_url)),
            None,
        )
        if view is not None and view not in displayed_maps:
            action = "Open Canada map" if view == "canada" else f"Open {MAPS[view][0].lower()} map"
            links.append(
                f'<li><a class="map-action" href="{map_view_url(view, session_id)}" target="map-view">'
                f'{icon("map")}{escape(action)}</a></li>'
            )
            displayed_maps.add(view)
        if view == "canada" or (view is not None and path == MAPS[view][2]):
            continue
        url = urlsplit(href)
        if url.scheme == "https" and url.netloc and not url.username:
            safe_href = href
        elif not url.scheme and not url.netloc and (
            path in {row[3] for row in MAPS.values()} or path in {"case-studies/build-info.json", "data/sources.json"}
        ):
            safe_href = path
        else:
            continue
        links.append(
            f'<li><a href="{escape(safe_href, quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{icon("document")}{label}</a></li>'
        )
    return f'<ul class="source-links">{"".join(links)}</ul>' if links else ""


def chat_sources(sources, session_id):
    links = source_links(sources, session_id)
    return f'<details class="chat-sources"><summary>Sources</summary>{links}</details>' if links else ""


def comparison_result(turn, session_id, open_comparison):
    plan = turn["comparison"]
    comparison_id = turn["comparison_id"]
    marker = f' id="comparison-update" data-comparison-id="{escape(comparison_id)}"' if comparison_id == open_comparison else ""
    label = "Sentinel-2B true colour · 10 m" if plan.get("scenes") else IMAGERY[plan["dataset"]].title
    mode = {"swipe": "Swipe", "split": "Side by side", "single": "Single"}[plan["mode"]]
    before = date.fromisoformat(plan["before"]).strftime("%b %d, %Y")
    after = date.fromisoformat(plan["after"]).strftime("%b %d, %Y")
    return f"""
<section class="comparison-result" aria-label="Comparison settings">
  <h3>{escape(plan["title"])}</h3>
  <p class="dataset">{escape(label)} · {mode}</p>
  <dl class="comparison-dates">
    <div><dt>Before</dt><dd>{before}</dd></div>
    <div><dt>After</dt><dd>{after}</dd></div>
  </dl>
  <p>{escape(plan.get("cloud_note","Checking cloud cover when the map opens."))}</p>
  <a{marker} href="{map_view_url("canada", session_id, comparison_id)}" target="map-view">{icon("map")} View on map</a>
</section>"""


def search_attribution(turn):
    html = turn.get("search_suggestions")
    if not html:
        return ""
    return (f'<iframe title="Google Search suggestions" style="width:100%;height:5rem;border:0" '
            f'sandbox="allow-popups allow-popups-to-escape-sandbox" referrerpolicy="no-referrer" '
            f'srcdoc="{escape(html, quote=True)}"></iframe>')


def chat_page(session_id, nonce, turns, gemini_enabled, colab, error="", open_comparison="", model_status=""):
    mode = model_status or ("Gemini configured" if gemini_enabled else "Project guide")
    method = "get" if colab else "post"
    fields = (
        f'<input type="hidden" name="session" value="{escape(session_id)}">'
        f'<input type="hidden" name="nonce" value="{escape(nonce)}">'
    )
    welcome = ""
    if not turns:
        starters = "".join(
            f'<button type="submit" name="question" value="{escape(prompt)}">'
            f'<span class="prompt-dot prompt-{index}"></span>{escape(prompt)}</button>'
            for index, prompt in enumerate(PROMPTS)
        )
        welcome = f"""
<div class="welcome">
  <h2>Explore with chat</h2>
  <p>Name a disaster to find its location and compare satellite dates, or choose an event from a map category.</p>
</div>
<form class="starters" action="chat" method="{method}">
  {fields}<h3>Try asking</h3>{starters}
</form>"""
    history = "".join(
        f'<article class="turn" aria-label="Question and answer">'
        f'<div class="asked"><p>{escape(turn["question"])}</p></div>'
        f'<div class="reply-head">{icon("sparkle")}<strong>{escape(turn["mode"])}</strong></div>'
        f'{answer_paragraphs(turn["answer"])}'
        f'{comparison_result(turn, session_id, open_comparison) if turn.get("comparison") else ""}'
        f'{chat_sources(turn["sources"], session_id)}{search_attribution(turn)}</article>'
        for turn in turns
    )
    reset = (
        f'<form action="chat" method="{method}">{fields}'
        f'<button class="new-chat" type="submit" name="reset" value="1">{icon("add")} New chat</button></form>'
        if turns else ""
    )
    feedback = f'<p class="feedback" role="alert">{escape(error)}</p>' if error else ""
    hint = (
        "Colab sends questions in the request URL. Use project questions only."
        if colab else "Answers are grounded in the project’s maps and documentation."
    )
    if gemini_enabled:
        hint = "Map questions can include a capture of the visible imagery. " + hint
    content = f"""
<div class="chat">
  <header class="chat-head">
    <span class="assistant-icon">{icon("sparkle")}</span>
    <div class="chat-label"><h1>Explorer assistant</h1><span class="mode">{escape(mode)}</span></div>
    {reset}
  </header>
  <main class="chat-log" aria-label="Chat messages" aria-live="polite" tabindex="0">
    {welcome}{history}{feedback}<div id="latest"></div>
  </main>
  <form class="composer" action="chat" method="{method}">
    <input type="hidden" id="viewer" name="viewer" value="" data-vision="{'yes' if gemini_enabled else 'no'}">
    {fields}<label for="question">Your question</label>
    <div class="composer-row">
      <input id="question" name="question" placeholder="Ask about the maps…" maxlength="600"
             autocomplete="off" aria-describedby="chat-hint" required>
      <button type="submit" class="send-question" aria-label="Send question">{icon("send")}</button>
    </div>
    <div class="view-prompts" id="view-prompts" aria-label="Ask about the current map" hidden>
      <button type="button" data-view-prompt="What do the colours in the current map mean?">Read the colours</button>
      <button type="button" data-view-prompt="What can you see in period A and period B in this view?">Compare A/B</button>
    </div>
    <p id="chat-hint">{hint}</p>
  </form>
</div>"""
    return document("Explorer assistant", content + '<script>(function(){\n  function showPending(q){\n    q=(q||\'\').trim(); if(!q) return;\n    var log=document.querySelector(\'.chat-log\'); if(!log) return;\n    var w=log.querySelector(\'.welcome\'); if(w) w.style.display=\'none\';\n    var s=log.querySelector(\'.starters\'); if(s) s.style.display=\'none\';\n    if(log.querySelector(\'.pending-turn\')) return;\n    var art=document.createElement(\'article\');\n    art.className=\'turn pending-turn\';\n    var asked=document.createElement(\'div\'); asked.className=\'asked\';\n    var p=document.createElement(\'p\'); p.textContent=q; asked.appendChild(p);\n    var head=document.createElement(\'div\'); head.className=\'reply-head\';\n    head.innerHTML=\'<strong>Explorer assistant</strong>\';\n    var think=document.createElement(\'div\'); think.className=\'thinking-bubble\';\n    think.innerHTML=\'<span class="thinking-dots"><i></i><i></i><i></i></span><span>Analyzing map &amp; event…</span>\';\n    art.appendChild(asked); art.appendChild(head); art.appendChild(think);\n    var latest=document.getElementById(\'latest\');\n    if(latest) log.insertBefore(art, latest); else log.appendChild(art);\n    log.scrollTop=log.scrollHeight;\n  }\n  document.addEventListener(\'DOMContentLoaded\',function(){\n    var comp=document.querySelector(\'.composer\');\n    if(comp){\n      comp.addEventListener(\'submit\',function(){\n        var inp=document.getElementById(\'question\');\n        if(inp && inp.value.trim()){\n          var text=inp.value;\n          showPending(text);\n          var hiddenQ=comp.querySelector(\'input[type=\"hidden\"][data-submitted-q]\');\n          if(!hiddenQ){\n            hiddenQ=document.createElement(\'input\');\n            hiddenQ.type=\'hidden\';\n            hiddenQ.name=\'question\';\n            hiddenQ.setAttribute(\'data-submitted-q\',\'1\');\n            comp.appendChild(hiddenQ);\n          }\n          hiddenQ.value=text;\n          inp.removeAttribute(\'name\');\n          inp.value=\'\';\n          inp.readOnly=true;\n          var btn=comp.querySelector(\'.send-question\'); if(btn) btn.disabled=true;\n        }\n      });\n    }\n    document.querySelectorAll(\'.starters button\').forEach(function(b){\n      b.addEventListener(\'click\',function(){ showPending(b.value || b.textContent); });\n    });\n  });\n})();</script>' + "<script>(function(){function scrollBottom(){var log=document.querySelector('.chat-log');if(log)log.scrollTop=log.scrollHeight;}if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',scrollBottom);}else{scrollBottom();}window.addEventListener('load',function(){scrollBottom();setTimeout(scrollBottom,120);});})();</script>", CHAT_STYLE, CHAT_VIEW_SCRIPT)
