const LEVELS = ['peek', 'medium', 'large'];
const FRACTIONS = [0.28, 0.49, 0.65];
const THRESHOLD = 7;

export const sheetStops = height => FRACTIONS.map(ratio => Math.round(height * ratio));
export function snapSheet(height, stops, current, travel) {
  const target = stops.reduce((nearest, stop, index) =>
    Math.abs(stop - height) < Math.abs(stops[nearest] - height) ? index : nearest, current);
  if (Math.abs(travel) >= 25 && current === target) {
    return Math.max(0, Math.min(stops.length - 1, current + Math.sign(travel)));
  }
  return target;
}

// Pointer capture on the handle only. The sheet body keeps native touch
// scrolling and the map remains interactive outside the sheet.
export function mountBottomSheet({ panel, handle, root, container, mobile }) {
  const label = handle.querySelector('[data-m-handle-label]');
  let level = 0, gesture = null, ignoredClickUntil = 0;
  const stops = () => sheetStops(container.clientHeight);
  const updateSize = height => root.style.setProperty('--map-sheet-size', height + 'px');
  function set(index) {
    level = Math.max(0, Math.min(LEVELS.length - 1, index));
    panel.dataset.sheetLevel = LEVELS[level];
    handle.setAttribute('aria-expanded', String(level > 0));
    label.textContent = ['Pull up for more', 'Pull up or down', 'Pull down for map'][level];
    handle.setAttribute('aria-label', level === 2 ? 'Collapse map drawer' : 'Expand map drawer');
    if (mobile() && container.clientHeight) updateSize(stops()[level]);
    else root.style.removeProperty('--map-sheet-size');
  }
  function reset() {
    const id = gesture?.id;
    gesture = null;
    if (id != null && handle.hasPointerCapture(id)) handle.releasePointerCapture(id);
    panel.classList.remove('sheet-dragging');
    set(level);
  }
  function end(event, commit) {
    if (!gesture || event.pointerId !== gesture.id) return;
    const { travel, height, moved } = gesture;
    reset();
    if (moved) ignoredClickUntil = performance.now() + 450;
    if (commit && moved) set(snapSheet(height, stops(), level, travel));
  }
  handle.addEventListener('pointerdown', event => {
    if (!mobile() || !event.isPrimary || event.button !== 0 || gesture) return;
    ignoredClickUntil = 0;
    const y = event.clientY, height = stops()[level];
    gesture = { id: event.pointerId, y, height, start: height, travel: 0, moved: false };
    handle.setPointerCapture(event.pointerId);
  });
  handle.addEventListener('pointermove', event => {
    if (!gesture || gesture.id !== event.pointerId) return;
    const travel = gesture.y - event.clientY;
    if (!gesture.moved && Math.abs(travel) < THRESHOLD) return;
    const bounds = stops();
    gesture.moved = true;
    gesture.travel = travel;
    gesture.height = Math.min(bounds.at(-1), Math.max(bounds[0], gesture.start + travel));
    panel.classList.add('sheet-dragging');
    updateSize(gesture.height);
  });
  handle.addEventListener('pointerup', event => end(event, true));
  handle.addEventListener('pointercancel', event => end(event, false));
  handle.addEventListener('lostpointercapture', event => end(event, false));
  handle.addEventListener('click', event => {
    if (event.detail > 0 && performance.now() < ignoredClickUntil) return;
    set(level === 2 ? 0 : level + 1);
  });
  handle.addEventListener('keydown', event => {
    const key = event.key;
    if (!['ArrowUp', 'ArrowDown', 'Home', 'End', 'Escape'].includes(key)) return;
    event.preventDefault();
    set(key === 'Home' || key === 'Escape' ? 0 : key === 'End' ? 2 : level + (key === 'ArrowUp' ? 1 : -1));
  });
  new ResizeObserver(() => { if (!gesture) set(level); }).observe(container);
  set(0);
  return { peek: () => set(0), reveal: () => set(Math.max(level, 1)) };
}
