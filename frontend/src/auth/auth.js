/** Sign in / register screen, session storage and an authenticated fetch. */
const TKEY = 'floodx.token';
const UKEY = 'floodx.user';
const API = () => window.FLOODX_CONFIG?.apiUrl || '/api/v1';

export const getToken = () => { try { return localStorage.getItem(TKEY) || ''; } catch { return ''; } };
export function setSession(token, user) {
    try { localStorage.setItem(TKEY, token); localStorage.setItem(UKEY, JSON.stringify(user)); } catch { /* private mode */ }
    window.FLOODX_USER = user;
}
export function clearSession() {
    try { localStorage.removeItem(TKEY); localStorage.removeItem(UKEY); } catch { /* ignore */ }
    window.FLOODX_USER = null;
}
export function logout() { clearSession(); location.reload(); }

/** FastAPI errors: a string, or a list of {msg} for validation problems. */
export function detailText(d) {
    if (typeof d === 'string') return d;
    if (Array.isArray(d)) return d.map((x) => String(x.msg || '').replace(/^Value error, /, '')).join('; ');
    return '';
}

/** fetch with the session token; an expired/invalid session sends the user back to sign in. */
export async function authFetch(url, opts = {}) {
    const r = await fetch(url, { ...opts, headers: { ...(opts.headers || {}), Authorization: `Bearer ${getToken()}` } });
    if (r.status === 401) logout();
    return r;
}

async function post(path, body) {
    let r;
    try {
        r = await fetch(API() + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    } catch { throw new Error('Cannot reach the FloodX server. Is the backend running?'); }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(detailText(j.detail) || `Request failed (HTTP ${r.status})`);
    return j;
}

async function fetchMe() {
    const t = getToken();
    if (!t) return null;
    try {
        const r = await fetch(API() + '/account/me', { headers: { Authorization: `Bearer ${t}` } });
        return r.ok ? await r.json() : null;
    } catch { return null; }
}

export async function ensureLogin() {
    const me = await fetchMe();
    if (me) { setSession(getToken(), me); return me; }
    clearSession();
    return showAuthScreen();
}

export function initUserChip(user) {
    const chip = document.getElementById('user-chip');
    if (!chip) return;
    chip.textContent = `${user.name} · ${user.role === 'rescue_team' ? 'rescue team' : 'user'}`;
    const btn = document.getElementById('logout-btn');
    if (btn) btn.onclick = logout;
}

const DEMOS = {
    user: { email: 'demo.user@floodx.local', password: 'Demo@1234' },
    rescue: { email: 'rescue.demo@floodx.local', password: 'Rescue@1234' },
};

function showAuthScreen() {
    const $ = (id) => document.getElementById(id);
    const screen = $('auth-screen');
    screen.hidden = false;
    return new Promise((resolve) => {
        const err = (m) => { $('auth-error').textContent = m || ''; };
        const tab = (which) => {
            const login = which === 'login';
            $('auth-form-login').hidden = !login; $('auth-form-register').hidden = login;
            $('auth-tab-login').classList.toggle('active', login); $('auth-tab-register').classList.toggle('active', !login);
            err('');
        };
        $('auth-tab-login').onclick = () => tab('login');
        $('auth-tab-register').onclick = () => tab('register');
        $('reg-role').onchange = (e) => { $('reg-invite-row').hidden = e.target.value !== 'rescue_team'; };
        const done = (res) => { setSession(res.token, res.user); screen.hidden = true; resolve(res.user); };
        const run = (path, body, btn) => {
            btn.disabled = true; err('');
            post(path, body).then(done).catch((e) => err(e.message)).finally(() => { btn.disabled = false; });
        };
        $('auth-form-login').onsubmit = (e) => {
            e.preventDefault();
            run('/account/login', { email: $('login-email').value, password: $('login-password').value }, e.submitter || e.target.querySelector('button[type=submit]'));
        };
        $('auth-form-register').onsubmit = (e) => {
            e.preventDefault();
            if ($('reg-password').value !== $('reg-password2').value) return err('Passwords do not match');
            run('/account/register', {
                name: $('reg-name').value, email: $('reg-email').value, password: $('reg-password').value,
                role: $('reg-role').value, invite_code: $('reg-invite').value,
            }, e.submitter || e.target.querySelector('button[type=submit]'));
        };
        document.querySelectorAll('[data-demo]').forEach((b) => {
            b.onclick = () => {
                const d = DEMOS[b.dataset.demo];
                tab('login'); $('login-email').value = d.email; $('login-password').value = d.password;
                $('auth-form-login').requestSubmit();
            };
        });
        tab('login');
        $('login-email').focus();
    });
}
