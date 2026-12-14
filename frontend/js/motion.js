/**
 * RailMitra motion system: explanatory animations, never a substitute for API truth.
 * No external dependencies. Animations honor prefers-reduced-motion.
 */
const STAGES = [
  { title: "CPU request", detail: "A ticket lookup enters the processor. CPU cores coordinate the booking workload.", key: "cpu" },
  { title: "Address translation", detail: "The TLB checks cached address translations; a miss consults the page table.", key: "tlb" },
  { title: "L1 cache lookup", detail: "The fastest cache checks whether the train or berth data is already nearby.", key: "l1" },
  { title: "Shared L2 cache", detail: "L1 misses can be served by the larger shared L2 cache when enabled.", key: "l2" },
  { title: "Memory and storage", detail: "Remaining misses reach main memory; DMA can reduce CPU work during storage transfers.", key: "ram" },
];
let playback = null;

export function animateOperation(label, steps = [], host = document.getElementById("operation-journey")) {
  if (!host) return () => {};
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const phases = steps.length ? steps : ["Sending request", "Waiting for server response"];
  host.hidden = false;
  host.innerHTML = "";
  const heading = document.createElement("div");
  heading.className = "operation-heading";
  heading.textContent = label;
  const track = document.createElement("div");
  track.className = "operation-track";
  const note = document.createElement("p");
  note.className = "operation-note";
  note.setAttribute("role", "status");
  note.setAttribute("aria-live", "polite");
  const nodes = phases.map((phase, i) => {
    const n = document.createElement("div");
    n.className = "operation-phase";
    const circle = document.createElement("span");
    circle.className = "operation-circle";
    circle.textContent = String(i + 1);
    const text = document.createElement("span");
    text.textContent = phase;
    n.append(circle, text);
    track.append(n);
    return n;
  });
  host.append(heading, track, note);
  let index = 0;
  let stopped = false;
  const draw = () => {
    nodes.forEach((node, i) => {
      node.classList.toggle("is-active", i === index);
      node.classList.toggle("is-complete", i < index);
    });
    note.textContent = phases[index] + "…";
  };
  draw();
  const interval = reduced ? null : window.setInterval(() => {
    if (index < phases.length - 1) { index++; draw(); }
  }, 950);
  return (success = true, message = "") => {
    if (stopped) return;
    stopped = true;
    window.clearInterval(interval);
    nodes.forEach(n => n.classList.remove("is-active"));
    if (success) nodes.forEach(n => n.classList.add("is-complete"));
    else host.classList.add("has-error");
    note.textContent = message || (success ? "Server confirmed — operation completed." : "Operation failed. Please retry.");
    window.setTimeout(() => { host.hidden = true; host.classList.remove("has-error"); }, success ? 1500 : 4000);
  };
}

export function mountMemoryWalkthrough(container, sim) {
  if (!container) return;
  if (playback) { playback(); playback = null; }
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const l2 = sim.cache.l2;
  const values = [
    sim.parallel.num_cores + " cores",
    (sim.virtual_memory.tlb_hit_rate * 100).toFixed(1) + "% TLB hit",
    (sim.cache.l1.hit_ratio * 100).toFixed(1) + "% L1 hit",
    l2 ? (l2.hit_ratio * 100).toFixed(1) + "% L2 hit" : "L2 disabled",
    sim.cache.main_memory_reads + " memory reads",
  ];
  container.replaceChildren();
  const card = document.createElement("section");
  card.className = "memory-tour";
  const header = document.createElement("div");
  header.className = "memory-tour-header";
  const title = document.createElement("h4");
  title.textContent = "Follow one memory request";
  const actions = document.createElement("div");
  actions.className = "memory-tour-actions";
  const replay = document.createElement("button");
  replay.type = "button";
  replay.className = "btn-secondary";
  replay.textContent = "↻ Replay";
  const pause = document.createElement("button");
  pause.type = "button";
  pause.className = "btn-secondary";
  pause.textContent = "Pause";
  actions.append(replay, pause);
  header.append(title, actions);
  const track = document.createElement("div");
  track.className = "memory-tour-track";
  const nodes = STAGES.map((stage, i) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "memory-tour-node";
    const count = document.createElement("span");
    count.className = "memory-tour-number";
    count.textContent = String(i + 1).padStart(2, "0");
    const label = document.createElement("strong");
    label.textContent = stage.title;
    const value = document.createElement("small");
    value.textContent = values[i];
    button.append(count, label, value);
    button.addEventListener("click", () => { stop(); select(i); pause.textContent = "Resume"; });
    track.append(button);
    return button;
  });
  const explanation = document.createElement("p");
  explanation.className = "memory-tour-detail";
  explanation.setAttribute("aria-live", "polite");
  card.append(header, track, explanation);
  container.append(card);
  let current = 0;
  let timer = null;
  let playing = false;
  function select(i) {
    current = i;
    nodes.forEach((node, n) => {
      node.classList.toggle("is-current", n === i);
      node.classList.toggle("is-visited", n < i);
      node.setAttribute("aria-pressed", String(n === i));
    });
    explanation.textContent = STAGES[i].detail + " · " + values[i] + ".";
  }
  function stop() { window.clearInterval(timer); timer = null; playing = false; }
  function play() {
    stop();
    if (reduced) { select(current); pause.textContent = "Resume"; return; }
    playing = true;
    pause.textContent = "Pause";
    timer = window.setInterval(() => {
      if (current >= STAGES.length - 1) { stop(); pause.textContent = "Replay"; return; }
      select(current + 1);
    }, 1900);
  }
  replay.addEventListener("click", () => { select(0); play(); });
  pause.addEventListener("click", () => {
    if (playing) { stop(); pause.textContent = "Resume"; }
    else { if (current === STAGES.length - 1) select(0); play(); }
  });
  select(0);
  if (!reduced) play();
  playback = stop;
}
