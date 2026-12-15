/* NAVORA — konfigurasi.
 *
 * Peta memakai Leaflet + OpenStreetMap. Keduanya gratis dan tanpa kunci API.
 *
 * Supabase dipakai untuk menyimpan foto, video, dan isi dari admin
 * secara permanen.
 *
 * API gratis yang dipakai:
 *   - OpenStreetMap Overpass API  : hotel (tanpa kunci)
 *   - Wikipedia/Wikimedia/Wikidata: budaya (tanpa kunci)
 *   - Open-Meteo                  : cuaca (tanpa kunci)
 *   - IANA Time Zone              : jam (tanpa kunci, di perangkat)
 *   - Sunrise-Sunset.org          : terbit/terbenam matahari (tanpa kunci)
 *   - AeroDataBox via RapidAPI    : jadwal pesawat (butuh kunci di bawah)
 *   - Azure AI Translator F0      : penerjemah online (butuh kunci di bawah)
 *
 * CATATAN KEAMANAN: kunci di file ini terlihat oleh pengunjung situs.
 * Batasi kunci RapidAPI ke aplikasi ini dan pakai kuota gratis F0 Azure.
 * Bila kunci kosong, aplikasi tetap jalan: pesawat memakai planedata.io,
 * penerjemah memakai kamus offline.
 */
window.NAVORA_CONFIG = {
  SUPABASE_URL: 'https://hzuyoaxyyzyawmolookw.supabase.co',
  SUPABASE_ANON_KEY: 'sb_publishable_XDTkFrsa0kovRIlrCdMQeg_DQv9JECU',

  /* AeroDataBox (RapidAPI): https://rapidapi.com/aerodatabox/api/aerodatabox */
  AERODATABOX_KEY: '',

  /* Azure AI Translator (F0): https://portal.azure.com -> Translator */
  AZURE_TRANSLATOR_KEY: '',
  AZURE_TRANSLATOR_REGION: 'southeastasia',
};
