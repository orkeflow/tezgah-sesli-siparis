# Tezgah: telefonla sesli sipariş

Toptancı ve dağıtımcıların telefonunu açan yapay zeka. Bayi arar, Tezgah konuşur, ürünleri firmanın
listesinden bulur, siparişi özetleyip sesli onay alır, kaydeder ve firma yetkilisine Telegram'dan
mesaj atar. İlk sektör: gıda ve içecek dağıtımı. **WhatsApp Sipariş Asistanından ayrı bir üründür;**
kod, veritabanı ve anahtar paylaşmaz.

Araştırma ve kararlar: Notion > 🧭 Orkeflow > Ürün planları > "Tezgah: Sesli Sipariş Araştırması".

## Stack
- **Ses:** Vapi (firma başına bir asistan; model OpenAI gpt-4.1, ses ElevenLabs "Zeynep", yazıya çevirme
  Deepgram nova-3). Asistan araçları ve görüşme sonu raporunu sunucuya `POST /vapi/{firma}` ile gönderir.
  İlk kurulum ElevenLabs Agents üzerindeydi; o yol kapalı.
- **Sunucu:** FastAPI, Railway projesi `tezgah`, servis `tezgah-sunucu` (7/24, uyku yok: çağrı anında cevap ister).
- **Veritabanı:** Railway Postgres sunucusunda ayrı `tezgah` veritabanı, ayrı `tezgah_uygulama` rolü.
  Bağlantı, sunucunun kök sertifikası `sema/db_kok_sertifika.pem` ile doğrulanır; sunucu adı da denetlenir.
- **RAG:** pgvector + pg_trgm karma arama. Ürünler ve firma bilgi metni OpenAI `text-embedding-3-small`
  ile vektörlenir; arama anlam (0.5) + yazı benzerliği (0.5) puanıyla sıralanır. Söylenen sayılar
  ("yirmi beş kiloluk") rakama çevrilir. Sonuç `kesin / belirsiz / bulunamadi` döner; belirsizde ajan sorar.

## Öğrenme ve denetim
- **Ürün adı öğrenme** (`app/ogrenme.py`): sipariş kalemindeki `bayinin_soyledigi` bayiye özel kaydedilir
  (`bayi_urun_adlari`); aynı söz `TEZGAH_ONERI_ESIGI` (2) farklı bayide görülünce firmaya Telegram'dan düğmeli
  öneri gider (`ad_onerileri`), onaylanınca ürünün diğer adlarına eklenip vektörü yenilenir.
- **Denetçi** (`app/denetci.py`): Vapi görüşme sonu raporunda konuşmayı `gpt-5.4-mini` puanlar, `cagrilar.denetim`e
  yazar, yüksek/orta önemli sorun varsa `TEZGAH_OPERATOR_CHAT_ID`'ye bildirir.
- Telegram düğmeleri: `POST /telegram/guncelleme` (`araclar/telegram_webhook.py` ile bağlanır). Yeni firma sohbet
  kimliğini bota `/start` yazarak öğrenir.
- Telegram kurulumu: firmaya önerilen yol ekip grubu. Bot gruba eklenince (ya da /start) sohbet kimliğini kendisi yazar
  (`TEZGAH_TELEGRAM_BOT_ADI`, varsayılan TezgahSiparis_Bot); düğme kararına basanın adı eklenir.
  Bağlama: `python araclar/telegram_bagla.py ata <kisa-ad> <chat_id>`.

## Toptancı paneli (`app/panel.py`, `app/panel_veri.py`, `app/sablonlar/`)
Yalnız toptancı içindir; bayi panele giremez. Giriş: Orkeflow firmaya kalıcı bir link verir
(`python araclar/panel_linki.py <kisa-ad>`, çıktıdaki link). Link `/panel/giris#k=<anahtar>`; anahtar adresin `#`
kısmında durur, sunucu kayıtlarına ve link önizlemesine gitmez; sayfa çalışanın adını sorar ve POST eder. Aynı link
firmadaki herkes içindir; yalnız sha256 özeti `panel_girisleri`'nde saklanır. Yeni link üretmek eskisini ve açık
oturumları geçersiz kılar (çalışan ayrılınca). Oturum çerezi `tezgah_oturum` (HttpOnly, Secure, 30 gün, yol `/panel`);
formlar oturuma bağlı CSRF değeriyle korunur. Telegram'daki `/panel` komutu kullanıcı kararıyla kaldırıldı (2026-12-06).
- Liste: tarih aralığı, durum, bayi araması; dakikada bir yenilenir. Ayrıntı: kalemler, bayi, görüşme özeti, geçmiş.
- Durumlar `yeni → hazirlaniyor → yolda → teslim`, `yeni|hazirlaniyor → iptal`. İptal ve teslim son durumdur.
  İptalde stok geri eklenir ve gruba not düşer. Her değişiklik `siparis_hareketleri`'ne kimin yaptığıyla yazılır.
- Adres `TEZGAH_PANEL_ADRESI` (varsayılan Railway adresi). Şema: `sema/0004_panel.sql`.
- Link aynı kalsın, sadece açık oturumlar kapansın: `python araclar/panel_oturum_kapat.py <kisa-ad>`.
  Canlı deneme: `python araclar/panel_dene.py`.

## Rehberler (`rehberler/`)
- `musteri_rehberi.html`: firmaya giden kurulum rehberi (listeler, telefon yönlendirme, Telegram, deneme),
  https://claude.ai/artifact/J9FThUksSqC7oYZka9HbZh
- `ornek_kurulum.html`: hayali Ege Gıda üzerinden gün gün kurulum (Orkeflow için),
  https://claude.ai/artifact/KSCifXNGPUoxfn8o4edV16
- Telefon: firma kendi adına Netgsm numarası alır, Vapi'ye BYO SIP trunk olarak bağlanır (Netgsm bilgi bankası
  "VAPI ile yapay zeka çağrı entegrasyonu"), eski numarası buraya yönlendirilir. **İnsana aktarma (transferCall,
  `firmalar.satis_hatti`) vapi_kur.py'de henüz yok**; ilk gerçek numarada eklenip denenecek.
- Denemeler: `araclar/ogrenme_dene.py` (geçici firma), `araclar/denetim_dene.py` (kayıtlı görüşmeler).

## Ses tarafı (Vapi)
Asistan `araclar/vapi_kur.py <firma>` ile kurulur/güncellenir (talimat: `ajan/talimat.md`, ses: ElevenLabs
"Zeynep", yazıya çevirme: Deepgram nova-3 + ürün/bayi adları). Sunucu ucu: `POST /vapi/{firma}`.
Son görüşmeler: `araclar/vapi_son_cagrilar.py`.

## Araçlar (ajanın çağırdığı uçlar)
Vapi tek uca yazar: `POST /vapi/{firma}`, başlık `X-Tezgah-Anahtar` (firmanın araç anahtarı). `tool-calls` mesajı
`bayi_bul|urun_ara|bilgi_ara|gecen_siparis|siparis_kaydet` araçlarını çalıştırır (arayan numara `bayi_bul`'a sunucuca
eklenir); `end-of-call-report` görüşmeyi `cagrilar`'a yazar ve denetçiyi başlatır. Aynı araçlar doğrudan
`POST /f/{firma}/arac/<arac>` olarak da açık (denemeler için). Eski `POST /elevenlabs/cagri-sonu` yalnız
`TEZGAH_ELEVENLABS_WEBHOOK_SIRRI` varsa çalışır; Vapi'de kullanılmaz.

Sağlık: `GET /saglik` veritabanına da bakar. Sorun yoksa `{"durum":"ok","veritabani":"ok"}`; veritabanına
ulaşamazsa yine HTTP 200 ile `{"durum":"sorunlu","veritabani":"hata: <Tür>"}` döner (Railway kurulum kontrolü yeni
sürümü reddetmesin diye). Gözcüler gövdedeki `sorunlu`'ya bakar.

## Yeni firma
1. `python araclar/firma_ekle.py <kisa-ad> "<Firma Adı>"` (anahtar master.env'e yazılır)
2. Klasöre `urunler.xlsx`, `bayiler.xlsx`, `bilgi.md` koy, `python araclar/yukle.py <kisa-ad> <klasör>`
3. Arama kalitesi: `python araclar/arama_dene.py <kisa-ad>`
4. Vapi asistanı: `python araclar/vapi_kur.py <kisa-ad>` (araç anahtarını master.env'den alır, firma adını,
   talimatı, araçları ve ürün/bayi adlarını koyar; ilk çalışmada `firmalar.vapi_asistan_id`'yi yazar, sonra günceller).
   Seçenekler: `--model`, `--ses <11labs voiceId | azure>`. Başka bir ElevenLabs sesi seçilirse önce
   `python araclar/vapi_ses.py <voice_id>`. Kontrol: `araclar/vapi_kontrol.py`, sohbet denemesi: `araclar/vapi_sohbet_dene.py`.
5. Telegram: firma grubu bota ekler (sohbet kimliği kendiliğinden yazılır) ya da `telegram_bagla.py ata <kisa-ad> <chat_id>`.
6. Telefon: firmanın Netgsm numarası Vapi'ye bağlanır ve asistana atanır (yukarıda "Rehberler").

## Kurulum ve deploy
`python -m venv .venv && .venv/Scripts/pip install -r requirements.txt -r requirements-dev.txt`,
şema: `python araclar/sema_kur.py`, test: `python -m pytest`.
Deploy: `RAILWAY_API_TOKEN` ile `railway up -p 3c72cfdb-f782-4f86-80cb-9ab50341ac29 -e production -s tezgah-sunucu -d`.
Değişkenler: `python araclar/railway_degisken.py HEDEF=MASTER_ADI` (değer ekrana basılmaz).
Başlatma komutu ve sağlık yolu Railway servisinde ayarlı (railway.json kullanılmaz).
