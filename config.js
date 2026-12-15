/* NAVORA — konfigurasi.
 *
 * Peta memakai Leaflet + OpenStreetMap. Keduanya gratis dan tanpa kunci API.
 *
 * Untuk menyimpan foto, video, dan isi dari admin secara permanen,
 * isi dua nilai dari proyek Supabase kamu di bawah ini.
 * Ambil di Supabase: Project Settings -> API.
 *   - Project URL
 *   - anon public key
 * Selama dua nilai ini kosong, aplikasi tetap jalan, tetapi unggahan
 * hanya tersimpan di browser ini dan tidak bisa dilihat orang lain.
 */
window.NAVORA_CONFIG = {
  SUPABASE_URL: '',
  SUPABASE_ANON_KEY: '',
};
