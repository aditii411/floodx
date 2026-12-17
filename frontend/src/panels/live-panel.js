/** Live Ops panel: identity + GPS sharing, live actor list, rescue destination form and feed. */
import { getState, subscribe } from '../state.js';
import { saveMe, startSharing, stopSharing, placeAtMapCentre, sendDispatch, focusDispatch, focusPoint } from '../live/tracker.js';
import { showToast } from '../toast.js';

const $ = (id) => document.getElementById(id);
function el(tag, props = {}, kids = []) {
    const n = Object.assign(document.createElement(tag), props);
    kids.forEach((k) => n.append(k));
    return n;
}
export function ago(iso, now = Date.now()) {
    const s = Math.max(0, Math.round((now - Date.parse(iso)) / 1000));
    return s < 60 ? `${s}s ago` : s < 3600 ? `${Math.round(s / 60)}m ago` : `${Math.round(s / 3600)}h ago`;
}

export function initLivePanel() {
    const panel = $('live-panel'), toggle = $('live-toggle');
    if (!panel || !toggle) return;
    toggle.onclick = () => { panel.classList.toggle('open'); };
    $('live-close').onclick = () => panel.classList.remove('open');

    const me = getState().live.me;
    $('live-role').value = me.role;
    $('live-name').value = me.label;
    $('live-id').textContent = me.actorId;
    $('live-role').disabled = true; $('live-name').disabled = true;   // identity is your account
    $('live-share').onclick = () => {
        if (getState().live.me.sharing) stopSharing(); else startSharing();
    };
    $('live-centre').onclick = placeAtMapCentre;

    $('dispatch-form').onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        try {
            await sendDispatch({ destination: f.destination.value, lat: f.lat.value, lng: f.lng.value, eta: f.eta.value, status: f.status.value });
            f.reset();
        } catch (err) { showToast(err.message, 'error'); }
    };

    let lastLive = null;
    const render = () => {
        const live = getState().live;
        if (live === lastLive) return;
        lastLive = live;
        $('live-share').textContent = live.me.sharing ? 'Stop sharing' : 'Share my location';
        $('live-share').classList.toggle('on', live.me.sharing);
        syncRole();
        renderActors(live);
        renderFeed(live);
    };
    subscribe(render);
    setInterval(() => { lastLive = null; render(); }, 10000);   // refresh "x s ago"
    render();
}

function syncRole() {
    const rescue = getState().live.me.role === 'rescue_team';
    $('dispatch-form').style.display = rescue ? 'grid' : 'none';
}

function renderActors(live) {
    const box = $('live-actors');
    const rows = Object.values(live.locations).sort((a, b) => a.role.localeCompare(b.role) || a.label.localeCompare(b.label));
    box.replaceChildren(...(rows.length ? rows : [el('div', { className: 'live-empty', textContent: 'No one is sharing a location yet.' })]).map((a) => {
        if (!a.actor_id) return a;
        const row = el('button', { className: 'live-row', type: 'button', title: 'Show on map' }, [
            el('span', { className: `live-dot ${a.role}` }),
            el('span', { className: 'live-name', textContent: a.label || a.actor_id }),
            el('span', { className: 'live-meta', textContent: `${a.role === 'rescue_team' ? 'rescue' : 'user'} · ${ago(a.updated_at)}` }),
        ]);
        row.onclick = () => focusPoint(a.lat, a.lng);
        return row;
    }));
}

function renderFeed(live) {
    const box = $('dispatch-feed');
    const items = live.dispatches.map((d) => {
        const eta = d.eta_minutes != null ? ` · ETA ${d.eta_minutes} min` : '';
        const row = el('button', { className: 'live-row dispatch' + (live.focus?.id === d.id ? ' focused' : ''), type: 'button', title: 'Show on map' }, [
            el('span', { className: 'dispatch-head', textContent: `${d.label || d.actor_id} → ${d.destination}` }),
            el('span', { className: 'live-meta', textContent: `${ago(d.created_at)}${eta}${d.target_lat != null ? ' · 📍' : ''}` }),
            ...(d.status_message ? [el('span', { className: 'dispatch-status', textContent: d.status_message })] : []),
        ]);
        row.onclick = () => focusDispatch(d);
        return row;
    });
    box.replaceChildren(...(items.length ? items : [el('div', { className: 'live-empty', textContent: 'No destination messages yet.' })]));
}
