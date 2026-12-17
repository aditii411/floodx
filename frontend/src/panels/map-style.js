/** Map style toggle: cycles hybrid → satellite → roadmap → terrain. */
import { showToast } from '../toast.js';
const STYLES = [['hybrid', 'Hybrid'], ['satellite', 'Satellite'], ['roadmap', 'Roads'], ['terrain', 'Terrain']];

export function initMapStyle(getMap) {
    const btn = document.getElementById('map-style-toggle');
    if (!btn) return;
    let i = 0;
    btn.textContent = STYLES[0][1];
    btn.onclick = () => {
        const map = getMap();
        if (!map) return showToast('Map not available (no Google Maps key)', 'warning');
        i = (i + 1) % STYLES.length;
        map.setMapTypeId(STYLES[i][0]);
        btn.textContent = STYLES[i][1];
    };
}
