/**
 * Live ops client: shares this browser's GPS (as role "user" or "rescue_team"), keeps every
 * actor's latest position, and the rescue destination feed. Backend contract:
 *   WS in : initial_state{live_locations,rescue_dispatches}, live_location, live_location_removed,
 *           rescue_dispatch, live_error
 *   WS out: location_update, location_stop        REST: POST /live/dispatch
 */
import { getState, setState } from '../state.js';
import { onMessage, send } from '../websocket.js';
import { showToast } from '../toast.js';
import { authFetch } from '../auth/auth.js';

const API = () => window.FLOODX_CONFIG?.apiUrl || '/api/v1';
const KEY = 'floodx.live.me';
export const STALE_MS = 5 * 60 * 1000;
const FOCUS_MS = 10000;
const SEND_EVERY_MS = 4000;
let _getMap = () => null;
let _watch = null;
let _lastSent = 0;
let _focusTimer = null;

export function setMapGetter(fn) { _getMap = fn; }

function patchLive(fn) {
    const live = getState().live;
    setState({ live: fn({ ...live }) });
}

export function loadMe() {
    const u = window.FLOODX_USER;   // identity comes from the signed-in account
    if (u) return { role: u.role, actorId: u.id, label: u.name, sharing: false };
    let saved = {};
    try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch { /* private mode */ }
    return {
        role: saved.role === 'rescue_team' ? 'rescue_team' : 'user',
        actorId: saved.actorId || 'u-' + Math.random().toString(36).slice(2, 8),
        label: saved.label || '',
        sharing: false,
    };
}

export function saveMe(patch) {
    const me = { ...getState().live.me, ...patch };
    try { localStorage.setItem(KEY, JSON.stringify({ role: me.role, actorId: me.actorId, label: me.label })); } catch { /* ignore */ }
    patchLive((l) => ({ ...l, me }));
    return me;
}

export function upsertLocation(loc) {
    if (!loc || !loc.actor_id) return;
    patchLive((l) => ({ ...l, locations: { ...l.locations, [loc.actor_id]: loc } }));
}

export function removeLocation(actorId) {
    patchLive((l) => {
        const { [actorId]: _gone, ...rest } = l.locations;
        return { ...l, locations: rest };
    });
}

export function addDispatch(d) {
    if (!d || !d.id) return;
    patchLive((l) => (l.dispatches.some((x) => x.id === d.id)
        ? l : { ...l, dispatches: [d, ...l.dispatches].slice(0, 50) }));
}

export function pruneStale(now = Date.now()) {
    const live = getState().live;
    const keep = Object.fromEntries(Object.entries(live.locations)
        .filter(([, v]) => now - Date.parse(v.updated_at) < STALE_MS));
    if (Object.keys(keep).length !== Object.keys(live.locations).length) {
        patchLive((l) => ({ ...l, locations: keep }));
    }
}

function pushLocation(lat, lng) {
    const { me } = getState().live;
    const data = { actor_id: me.actorId, role: me.role, lat, lng, label: me.label || me.actorId };
    if (!send({ type: 'location_update', data })) {
        authFetch(`${API()}/live/location`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
            .then((r) => { if (r.ok) return r.json().then(upsertLocation); }).catch(() => {});
    }
}

export function startSharing() {
    if (!navigator.geolocation) { showToast('This device has no GPS / geolocation', 'warning'); return false; }
    if (_watch !== null) return true;
    _watch = navigator.geolocation.watchPosition((pos) => {
        const now = Date.now();
        if (now - _lastSent < SEND_EVERY_MS) return;
        _lastSent = now;
        pushLocation(pos.coords.latitude, pos.coords.longitude);
    }, (err) => { showToast(`Location error: ${err.message}`, 'error'); stopSharing(); },
    { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 });
    saveMe({ sharing: true });
    return true;
}

export function stopSharing() {
    if (_watch !== null) { navigator.geolocation.clearWatch(_watch); _watch = null; }
    const { me } = getState().live;
    if (!send({ type: 'location_stop', data: { actor_id: me.actorId } })) {
        authFetch(`${API()}/live/location/${encodeURIComponent(me.actorId)}`, { method: 'DELETE' }).catch(() => {});
    }
    removeLocation(me.actorId);
    saveMe({ sharing: false });
}

/** Desktop/demo fallback: publish the map centre as this actor's position once. */
export function placeAtMapCentre() {
    const map = _getMap();
    const c = map && map.getCenter && map.getCenter();
    const lat = c ? c.lat() : window.FLOODX_CONFIG?.center?.lat;
    const lng = c ? c.lng() : window.FLOODX_CONFIG?.center?.lng;
    if (lat == null) return showToast('No map centre available', 'warning');
    pushLocation(lat, lng);
}

export async function sendDispatch(form) {
    const { me } = getState().live;
    const body = {
        actor_id: me.actorId, role: me.role, label: me.label || me.actorId,
        destination: form.destination.trim(), status_message: (form.status || '').trim(),
    };
    if (form.lat !== '' && form.lng !== '') { body.target_lat = Number(form.lat); body.target_lng = Number(form.lng); }
    if (form.eta !== '') body.eta_minutes = Number(form.eta);
    const r = await authFetch(`${API()}/live/dispatch`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!r.ok) {
        const j = await r.json().catch(() => ({}));
        const d = j.detail;
        throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map((x) => x.msg).join('; ') : `HTTP ${r.status}`);
    }
    addDispatch(await r.json());
}

/** Pan/zoom to a dispatch's target (or its sender's last position) and highlight it for 10 s. */
export function focusDispatch(d) {
    const live = getState().live;
    const sender = live.locations[d.actor_id];
    const t = d.target_lat != null ? { lat: d.target_lat, lng: d.target_lng } : sender ? { lat: sender.lat, lng: sender.lng } : null;
    if (!t) return showToast('This message has no map position yet', 'warning');
    focusPoint(t.lat, t.lng, d.id);
}

export function focusPoint(lat, lng, id = null) {
    const map = _getMap();
    if (map) { map.panTo({ lat, lng }); if ((map.getZoom() || 0) < 15) map.setZoom(15); }
    else showToast('Map unavailable (no Maps key) — position highlighted in the feed only', 'warning');
    patchLive((l) => ({ ...l, focus: { lat, lng, id, until: Date.now() + FOCUS_MS } }));
    clearTimeout(_focusTimer);
    _focusTimer = setTimeout(() => patchLive((l) => ({ ...l, focus: null })), FOCUS_MS + 50);
}

export function initTracker() {
    setState({ live: { me: loadMe(), locations: {}, dispatches: [], focus: null } });
    onMessage('initial_state', (d) => {
        (d.live_locations || []).forEach(upsertLocation);
        (d.rescue_dispatches || []).slice().reverse().forEach(addDispatch);
    });
    onMessage('live_location', upsertLocation);
    onMessage('live_location_removed', (d) => removeLocation(d.actor_id));
    onMessage('rescue_dispatch', (d) => {
        const fresh = !getState().live.dispatches.some((x) => x.id === d.id);
        addDispatch(d);
        if (fresh) showToast(`${d.label || d.actor_id} → ${d.destination}`, 'info');
    });
    onMessage('live_error', (d) => showToast(d.message || 'Live ops error', 'error'));
    setInterval(() => pruneStale(), 15000);
}
