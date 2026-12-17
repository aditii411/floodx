import { describe, it, expect, beforeEach } from 'vitest';
import { getState, setState } from '../state.js';
import { upsertLocation, removeLocation, addDispatch, pruneStale, STALE_MS } from '../live/tracker.js';
import { buildLiveLayers } from '../map/layers.js';
import { agentState, AGENTS } from '../panels/agent-status.js';
import { ago } from '../panels/live-panel.js';

const fresh = () => setState({ live: { me: { role: 'user', actorId: 'u1', label: '', sharing: false }, locations: {}, dispatches: [], focus: null } });
const loc = (id, role = 'user', t = new Date().toISOString()) => ({ actor_id: id, role, lat: 27.7, lng: 85.3, label: id, updated_at: t });

describe('live tracker state', () => {
    beforeEach(fresh);
    it('upserts and removes actors of both roles', () => {
        upsertLocation(loc('u2')); upsertLocation(loc('r1', 'rescue_team'));
        expect(Object.keys(getState().live.locations).sort()).toEqual(['r1', 'u2']);
        upsertLocation({ ...loc('u2'), lat: 28 });
        expect(getState().live.locations.u2.lat).toBe(28);
        removeLocation('u2');
        expect(getState().live.locations.u2).toBeUndefined();
    });
    it('dedupes dispatches by id, newest first, capped at 50', () => {
        addDispatch({ id: 'a', destination: 'X' }); addDispatch({ id: 'a', destination: 'X' }); addDispatch({ id: 'b', destination: 'Y' });
        expect(getState().live.dispatches.map((d) => d.id)).toEqual(['b', 'a']);
        for (let i = 0; i < 60; i++) addDispatch({ id: 'n' + i, destination: 'Z' });
        expect(getState().live.dispatches.length).toBe(50);
    });
    it('prunes stale positions only', () => {
        upsertLocation(loc('old', 'user', new Date(Date.now() - STALE_MS - 1000).toISOString())); upsertLocation(loc('new'));
        pruneStale();
        expect(Object.keys(getState().live.locations)).toEqual(['new']);
    });
});

describe('live map layers', () => {
    it('builds actor, label, target and focus layers', () => {
        const live = { locations: { r1: loc('r1', 'rescue_team') }, dispatches: [{ id: 'a', target_lat: 27.7, target_lng: 85.3 }], focus: { lat: 1, lng: 1, until: Date.now() + 5000 } };
        expect(buildLiveLayers(live).map((l) => l.id)).toEqual(['dispatch-targets', 'live-actors', 'live-labels', 'live-focus']);
        expect(buildLiveLayers({ locations: {}, dispatches: [], focus: { until: 1 } })).toEqual([]);
    });
});

describe('agent status + helpers', () => {
    it('lists the 8 agents', () => { expect(AGENTS.map((a) => a[0])).toEqual(['Sentinel', 'GLOF', 'Predict', 'Urban', 'Alert', 'Resource', 'Disease', 'Orchestrator']); });
    it('is idle before any event', () => { expect(agentState('Sentinel', 'sentinel_agent')).toBe('idle'); });
    it('formats relative time', () => { expect(ago(new Date(Date.now() - 30000).toISOString())).toBe('30s ago'); });
});
