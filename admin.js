/* NAVORA — halaman admin (tersembunyi, tidak tertaut dari aplikasi) */
const CFG = window.NAVORA_CONFIG || {};
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));

const COUNTRIES = [
  ['thailand', 'Thailand'], ['indonesia', 'Indonesia'], ['vietnam', 'Vietnam'],
  ['malaysia', 'Malaysia'], ['singapura', 'Singapura'], ['filipina', 'Filipina'],
  ['kamboja', 'Kamboja'], ['laos', 'Laos'], ['myanmar', 'Myanmar'],
  ['brunei', 'Brunei'], ['timorleste', 'Timor-Leste'],
];

let sb = null;
if (CFG.SUPABASE_URL && CFG.SUPABASE_ANON_KEY && window.supabase) {
  sb = window.supabase.createClient(CFG.SUPABASE_URL, CFG.SUPABASE_ANON_KEY);
}

function msg(el, text, ok) {
  el.textContent = text || '';
  el.classList.toggle('ok', !!ok);
}

function showLogin(text) {
  $('#loginView').hidden = false;
  $('#panelView').hidden = true;
  $('#logout').hidden = true;
  $('#who').textContent = '';
  if (text) msg($('#loginMsg'), text);
}

/* ---------- pilihan negara ---------- */
$('#eCountry').innerHTML = COUNTRIES
  .map(([k, n]) => `<option value="${k}">${n}</option>`).join('');

/* ---------- masuk / keluar ---------- */
$('#loginBtn').addEventListener('click', async () => {
  if (!sb) return msg($('#loginMsg'), 'Penyimpanan online belum diatur. Isi SUPABASE_URL dan SUPABASE_ANON_KEY di config.js.');
  const email = $('#email').value.trim();
  const password = $('#password').value;
  if (!email || !password) return msg($('#loginMsg'), 'Isi email dan kata sandi.');
  msg($('#loginMsg'), 'Memeriksa...');
  const { error } = await sb.auth.signInWithPassword({ email, password });
  if (error) return msg($('#loginMsg'), 'Gagal masuk: ' + error.message);
  msg($('#loginMsg'), '');
  openPanel();
});

$('#signupBtn').addEventListener('click', async () => {
  if (!sb) return msg($('#loginMsg'), 'Penyimpanan online belum diatur. Isi SUPABASE_URL dan SUPABASE_ANON_KEY di config.js.');
  const email = $('#email').value.trim();
  const password = $('#password').value;
  if (!email || password.length < 6) return msg($('#loginMsg'), 'Isi email dan kata sandi minimal 6 karakter.');
  msg($('#loginMsg'), 'Membuat akun...');
  const { data, error } = await sb.auth.signUp({ email, password });
  if (error) return msg($('#loginMsg'), 'Gagal: ' + error.message);
  if (!data.session) {
    return msg($('#loginMsg'), 'Akun dibuat. Cek email untuk konfirmasi, lalu klik Masuk.', true);
  }
  msg($('#loginMsg'), '');
  openPanel();
});

$('#logout').addEventListener('click', async () => {
  if (sb) await sb.auth.signOut();
  showLogin('Kamu sudah keluar.');
});

/* ---------- buka panel ---------- */
async function openPanel() {
  if (!sb) return showLogin();
  const { data: { user } } = await sb.auth.getUser();
  if (!user) return showLogin();
  const { data: prof, error } = await sb.from('profiles').select('is_admin').eq('id', user.id).maybeSingle();
  if (error || !prof || !prof.is_admin) {
    await sb.auth.signOut();
    return showLogin('Akun ini bukan admin.');
  }
  $('#loginView').hidden = true;
  $('#panelView').hidden = false;
  $('#logout').hidden = false;
  $('#who').textContent = user.email || '';
  loadEntries();
  loadPosts();
}

/* ---------- tab ---------- */
document.querySelectorAll('.tabs button').forEach(b => {
  b.addEventListener('click', () => {
    document.querySelectorAll('.tabs button').forEach(x => x.classList.remove('is-active'));
    b.classList.add('is-active');
    $('#tabIsi').hidden = b.dataset.tab !== 'isi';
    $('#tabJurnal').hidden = b.dataset.tab !== 'jurnal';
  });
});

/* ---------- isi ASEAN ---------- */
async function loadEntries() {
  const box = $('#entryList');
  if (!box) return;
  const { data, error } = await sb.from('guide_entries').select('*').order('created_at', { ascending: false });
  if (error) { box.innerHTML = `<p class="empty">Gagal memuat: ${esc(error.message)}</p>`; return; }
  if (!data.length) { box.innerHTML = '<p class="empty">Belum ada isi tambahan.</p>'; return; }
  box.innerHTML = data.map(e => {
    const name = (COUNTRIES.find(c => c[0] === e.country_key) || [e.country_key, e.country_key])[1];
    const sec = e.section === 'food' ? 'Makanan khas' : 'Tradisi';
    return `<article class="item">
      ${e.photo_url ? `<img src="${esc(e.photo_url)}" alt="">` : ''}
      <div class="item__txt">
        <b>${esc(e.title)}</b>
        <small>${esc(name)} · ${sec}</small>
        ${e.body ? `<p>${esc(e.body)}</p>` : ''}
      </div>
      <button class="del" data-del-entry="${e.id}">Hapus</button>
    </article>`;
  }).join('');
}

$('#entryForm').addEventListener('submit', async e => {
  e.preventDefault();
  if (!sb) return msg($('#entryMsg'), 'Penyimpanan online belum diatur.');
  const title = $('#eTitle').value.trim();
  if (!title) return msg($('#entryMsg'), 'Judul tidak boleh kosong.');
  const btn = $('#entrySave');
  btn.disabled = true;
  msg($('#entryMsg'), 'Menyimpan...');

  let photoUrl = null;
  const file = $('#ePhoto').files[0];
  if (file) {
    const ext = (file.name.split('.').pop() || 'jpg').toLowerCase().replace(/[^a-z0-9]/g, '');
    const path = Date.now() + '-' + Math.random().toString(36).slice(2, 8) + '.' + ext;
    const up = await sb.storage.from('guide').upload(path, file, { cacheControl: '31536000', upsert: false });
    if (up.error) { btn.disabled = false; return msg($('#entryMsg'), 'Gagal unggah foto: ' + up.error.message); }
    photoUrl = sb.storage.from('guide').getPublicUrl(path).data.publicUrl;
  }

  const ins = await sb.from('guide_entries').insert({
    country_key: $('#eCountry').value,
    section: $('#eSection').value,
    title,
    body: $('#eBody').value.trim(),
    photo_url: photoUrl,
  });
  btn.disabled = false;
  if (ins.error) return msg($('#entryMsg'), 'Gagal menyimpan: ' + ins.error.message);
  msg($('#entryMsg'), 'Tersimpan.', true);
  $('#eTitle').value = '';
  $('#eBody').value = '';
  $('#ePhoto').value = '';
  loadEntries();
});

$('#entryList').addEventListener('click', async e => {
  const b = e.target.closest('[data-del-entry]');
  if (!b) return;
  if (!confirm('Hapus isi ini?')) return;
  const { error } = await sb.from('guide_entries').delete().eq('id', b.dataset.delEntry);
  if (error) return alert('Gagal menghapus: ' + error.message);
  loadEntries();
});

/* ---------- jurnal ---------- */
async function loadPosts() {
  const box = $('#postList');
  if (!box) return;
  const { data, error } = await sb.from('posts').select('*').order('created_at', { ascending: false }).limit(100);
  if (error) { box.innerHTML = `<p class="empty">Gagal memuat: ${esc(error.message)}</p>`; return; }
  if (!data.length) { box.innerHTML = '<p class="empty">Belum ada postingan jurnal.</p>'; return; }
  box.innerHTML = data.map(p => {
    const media = p.kind === 'video'
      ? `<video src="${esc(p.media_url)}" muted playsinline preload="metadata"></video>`
      : `<img src="${esc(p.media_url)}" alt="">`;
    return `<article class="item">
      ${media}
      <div class="item__txt">
        <b>${esc(p.name || 'Tamu')}</b>
        <small>${new Date(p.created_at).toLocaleString('id-ID')} · ${p.kind === 'video' ? 'Video' : 'Foto'}</small>
        ${p.caption ? `<p>${esc(p.caption)}</p>` : ''}
      </div>
      <button class="del" data-del-post="${p.id}">Hapus</button>
    </article>`;
  }).join('');
}

$('#postList').addEventListener('click', async e => {
  const b = e.target.closest('[data-del-post]');
  if (!b) return;
  if (!confirm('Hapus postingan ini?')) return;
  const { error } = await sb.from('posts').delete().eq('id', b.dataset.delPost);
  if (error) return alert('Gagal menghapus: ' + error.message);
  loadPosts();
});

/* ---------- mulai ---------- */
(async function start() {
  if (!sb) {
    return msg($('#loginMsg'), 'Penyimpanan online belum diatur. Isi SUPABASE_URL dan SUPABASE_ANON_KEY di config.js.');
  }
  const { data } = await sb.auth.getSession();
  if (data.session) openPanel();
})();
