/** 8-agent status strip: active (recent event) / idle (registered) / offline (not registered). */
import { onMessage } from '../websocket.js';

const API = () => window.FLOODX_CONFIG?.apiUrl || '/api/v1';
export const AGENTS = [
    ['Sentinel', 'sentinel_agent'], ['GLOF', 'glof_agent'], ['Predict', 'flood_predict_agent'], ['Urban', 'urban_risk_agent'],
    ['Alert', 'alert_agent'], ['Resource', 'resource_agent'], ['Disease', 'disease_risk_agent'], ['Orchestrator', null],
];
const CHANNEL_AGENT = {
    anomaly_alerts: 'Sentinel', glof_emergencies: 'GLOF', flood_forecasts: 'Predict', urban_risk: 'Urban',
    alert_dispatches: 'Alert', resource_orders: 'Resource', disease_risk: 'Disease',
    compound_threats: 'Orchestrator', phase_transition: 'Orchestrator',
};
const ACTIVE_MS = 5000;
const lastSeen = {};
let registered = null;   // Set of agent_ids, or null when the API is unreachable

export function agentState(name, id, now = Date.now()) {
    if (now - (lastSeen[name] || 0) < ACTIVE_MS) return 'active';
    if (id && registered && !registered.has(id)) return 'offline';
    return 'idle';
}

export function initAgentStatus() {
    const box = document.getElementById('agent-status');
    if (!box) return;
    const chips = Object.fromEntries(AGENTS.map(([name]) => {
        const c = document.createElement('span');
        c.className = 'agent-chip idle'; c.textContent = name; c.dataset.agent = name;
        box.append(c);
        return [name, c];
    }));
    const paint = () => AGENTS.forEach(([name, id]) => {
        const s = agentState(name, id);
        chips[name].className = `agent-chip ${s}`;
        chips[name].title = `${name}: ${s}`;
    });
    Object.entries(CHANNEL_AGENT).forEach(([ch, name]) => onMessage(ch, () => { lastSeen[name] = Date.now(); paint(); }));
    const load = () => fetch(`${API()}/flood/agents`).then((r) => (r.ok ? r.json() : []))
        .then((rows) => { registered = new Set(rows.map((a) => a.agent_id)); paint(); }).catch(() => {});
    load();
    setInterval(paint, 1000);
    setInterval(load, 30000);
}
