const form = document.querySelector('#cad-draft');
const notice = document.querySelector('#cad-status');
const launch = document.querySelector('#cad-desktop');
const save = document.querySelector('#cad-save');
const hub = new URL(location.href);
hub.port = form.dataset.hubPort;
hub.pathname = '/';
document.querySelector('#hub-signin').href = hub.href;
let active;

async function request(url, options) {
    const response = await fetch(url, { ...options, cache: 'no-store' });
    if (response.ok) return response;
    if (response.status === 401 && url.startsWith('/hub/')) {
        throw new Error('Sign in to DesignHub in the other tab, then try again.');
    }
    const body = await response.json().catch(() => null);
    throw new Error(body?.error || `Request failed (${response.status}).`);
}

async function json(url, options) {
    return (await request(url, options)).json();
}

function editable(view) {
    const target = view.perms.editTarget;
    const item = target === 'main' ? view.current : view.draft;
    const hash = target === 'main' ? view.hash : view.draftHash;
    if (!view.perms.edit || !item || !hash || (target === 'main' && item.status !== 'Draft')) {
        throw new Error('Open an engineering item with an editable draft.');
    }
    return { item, hash, target, changeOrder: view.co?.id };
}

form.addEventListener('submit', async event => {
    event.preventDefault();
    form.querySelector('button').disabled = true;
    notice.textContent = 'Loading the draft model...';
    try {
        const user = await json('/hub/api/me');
        const id = form.elements.record.value.trim().toUpperCase();
        const endpoint = '/hub/api/items/' + encodeURIComponent(id);
        const draft = editable(await json(endpoint));
        const models = (draft.item.files || []).filter(file => /\.fcstd$/i.test(file.name));
        if (models.length !== 1) throw new Error('This demo expects exactly one FCStd attachment on the draft.');
        const file = models[0];
        const source = '/hub/api/records/' + encodeURIComponent(id) + '/files/' + file.sha256;
        const blob = await (await request(source)).blob();
        const name = 'draft-' + crypto.randomUUID() + '.FCStd';
        const data = new FormData();
        data.append('csrf', form.dataset.csrf);
        data.append('file', blob, name);
        data.append('launch', '1');
        await request('/upload', { method: 'POST', body: data, redirect: 'follow' });
        active = { endpoint, name, file, draft, id, userId: user.id };
        launch.hidden = false;
        save.disabled = false;
        notice.textContent = `${id} loaded. Open the desktop, edit and save in FreeCAD, then return here and select Save to draft.`;
    } catch (error) {
        notice.textContent = error.message;
    } finally {
        form.querySelector('button').disabled = false;
    }
});

save.addEventListener('click', async () => {
    if (!active) return;
    save.disabled = true;
    form.querySelector('button').disabled = true;
    notice.textContent = 'Saving to DesignHub...';
    try {
        const { endpoint, draft, file, name, id, userId } = active;
        const user = await json('/hub/api/me');
        if (user.id !== userId) throw new Error('Sign in as the engineer who opened this working copy.');
        const current = editable(await json(endpoint));
        if (current.hash !== draft.hash || current.target !== draft.target ||
            current.changeOrder !== draft.changeOrder) {
            throw new Error('The draft changed in DesignHub. Your FreeCAD working copy is still saved in the workspace.');
        }
        const model = await (await request('/files/' + encodeURIComponent(name))).blob();
        const csrf = { 'X-CSRF-Token': user.csrf };
        const uploaded = await json('/hub/api/files?name=' + encodeURIComponent(file.name), {
            method: 'POST', body: model, headers: { ...csrf, 'Content-Type': 'application/octet-stream' }
        });
        if (file.sha256 === uploaded.sha256) {
            notice.textContent = 'DesignHub already has this version. Save your changes in FreeCAD first.';
            return;
        }
        const files = current.item.files.map(existing => existing.sha256 === file.sha256 && existing.name === file.name
            ? { ...uploaded, role: existing.role } : existing);
        const saved = await json(endpoint, {
            method: 'PUT', headers: { ...csrf, 'Content-Type': 'application/json' },
            body: JSON.stringify({ item: { ...current.item, files }, base: current.hash, comment: 'Save from browser FreeCAD' })
        });
        active.draft.hash = saved.hash;
        active.file = uploaded;
        notice.textContent = `Saved the FreeCAD model to ${id}. Update its STEP and STL exports before release if the geometry changed.`;
    } catch (error) {
        notice.textContent = error.message;
    } finally {
        save.disabled = false;
        form.querySelector('button').disabled = false;
    }
});
