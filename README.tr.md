# ANAR Sound

[English](README.md) · **Türkçe**

Şarkıları vokal, davul, bas ve diğer parçalara ayıran, tempo ve tonunu değiştiren ücretsiz açık kaynak kodlu Windows programı. Çevrimdışı çalışabilir. Ekran kartı üzerinden çalışır.

![ANAR Sound](docs/main.png)

Proje sahibi: **ANAR** · Lisans: **GPL-3.0-or-later** (bkz. `LICENSE`, `THIRD_PARTY_NOTICES.md`)

## Kurulum

**Kurulum dosyasıyla (önerilen):** [Releases](https://github.com/siranar/anar-sound/releases) sayfasından `ANAR-Sound-Setup-x.y.z.exe` dosyasını indirip çalıştır.
- Hangi araçların kurulacağını seçebilirsin: vuruş tespiti, vokal araçları, şarkı sözleri, modellerin şimdiden indirilmesi, masaüstü kısayolu.
- Python, ekran kartına uygun PyTorch ve paketler kendiliğinden indirilir. Yönetici izni gerekmez; program `%LOCALAPPDATA%\Programs\ANAR Sound` klasörüne kurulur.
- Seçmediğin araçları sonra programın içinden kurabilirsin: **Araç Paneli** > araç > **Kur**.
- Kaldırmak için: Windows Ayarlar > Uygulamalar > ANAR Sound > Kaldır.

**Geliştirici kurulumu:** depoyu indir, `install.bat` dosyasını çalıştır (Python 3.12 ve paketleri kurar), sonra `run.bat` ile aç.

**Kurulum dosyasını derlemek:** [uv](https://github.com/astral-sh/uv/releases) `uv.exe` dosyasını `tools\` klasörüne koy, sonra `makensis installer\ANARSound.nsi` (NSIS 3). Çıktı `dist\` klasörüne yazılır.

Sorun olursa: program klasöründeki `logs\crash.log` ve `logs\app.log`.

Stem Studio 0.5 kullandıysan: ilk açılışta `Belgeler\StemStudio` klasörü `Belgeler\ANAR Sound` olarak taşınır, projeler ve ayrılmış şarkılar yerinde kalır.

## Ayırma

Ayırma her zaman en yüksek kalitede yapılır (hibrit yöntem):

1. **BS-RoFormer** şarkıyı vokal ve enstrümantal olarak ayırır. Vokale enstrüman sızması en az olan açık modellerden biridir.
2. **HT-Demucs (ince ayarlı)** enstrümantali davul, bas ve diğer (6 stem seçilirse + gitar, piyano) olarak ayırır.

Vuruşlar ve tempo **Beat This!**, ton librosa ile bulunur. İlk ayırmada modeller (yaklaşık 1 GB) bir kez indirilir. Aynı şarkıyı tekrar eklersen ayırma yeniden yapılmaz.

## Kullanım

- **Şarkı ekle** ya da dosyayı pencereye sürükle; sonra kaç parçaya ayrılacağını seç (4, 6 ya da istediğin parçalar). Sonradan şarkının yanındaki **+** tuşuyla parça ekleyebilir ya da 4'ten 6'ya geçebilirsin (MP3, WAV, FLAC, M4A, AAC, OGG, OPUS, WMA, AIFF; MP4, MOV, MKV gibi video dosyalarından da ses alınır).
- **Kanallar:** M (sustur), S (solo), pan düğmesi, ses. dB değerine tıklayıp yeni değer yazabilirsin; sürgünün ortasındaki çentik 0 dB, en sağı +12 dB, çift tık 0 dB'ye döner. Pan düğmesini sürükle, çift tıkla ortala. Kanala sağ tıklayınca tek kanalı dışa aktarabilirsin.
- **Zaman çizelgesi:** Cetvele ya da dalga formuna tıklayınca o noktaya gidilir. Ctrl + tekerlek yakınlaştırır, Shift + tekerlek kaydırır. Üst çubuktaki büyüteç tuşları ve Ctrl +, Ctrl -, Ctrl 0 de çalışır.
- **Tempo ve ton:** Şarkının üstündeki Tempo, Ton ve Başlangıç değerlerine tıkla, yenisini gir, **Uygula**'ya bas. Tempo penceresinde algılanan tempoyu düzeltebilir (÷ 2, × 2) ya da başka bir şarkıya eşitleyebilirsin. Yalnızca duyulan kanallar işlenir; sesini sonradan açtığın kanal o an işlenir.
- **Kalite modu / Performans modu** (üst çubuk):
  - Kalite: dinlerken de en yüksek kalite (Rubber Band R3). Daha uzun sürer.
  - Performans: dinlerken hızlı motor (Signalsmith Stretch), çok küçük kalite farkı. Dışa aktarırken yine Rubber Band R3 ile yeniden işlenir.
- **Dil:** Türkçe, English, Deutsch, Español, Français. Kurulumda seçilir; sonra üst çubuğun sağındaki dil kısaltmasından (TR, EN…) değiştirilebilir.
- **Tema:** Araç Paneli > Görünüm > Koyu tema. Program açık temayla açılır.
- **Kısayollar:** Boşluk oynat/duraklat, Home başa dön, Ctrl+S kaydet, Ctrl+O aç.

## Araç Paneli

Soldaki listeden her özellik tek tuşla açılıp kapanır, sağda açıklaması ve uyarıları yazar.

| Araç | Ne yapar |
|---|---|
| Yankı silme | Vokaldeki reverb ve oda yankısını azaltır (Mel-Band RoFormer De-Reverb) |
| Vokal temizleme | Vokaldeki gürültü ve kırıntıları temizler (Mel-Band RoFormer Denoise) |
| Ana / arka vokal ayırma | Vokali ana vokal ve arka vokal kanallarına böler (Mel-Band RoFormer Karaoke) |
| Şarkı sözleri | Sözleri yazar, çalarken o anki satırı gösterir, .lrc / .txt kaydeder (Whisper) |
| Metronom | Vuruşlara oturan tık kanalı ekler |
| Vuruş çizgileri | Dalga formuna vuruş/ölçü çizgileri, cetvele ölçü numaraları ekler |

## Dışa aktarma

Dışa aktar tuşları bir pencere açar: dosya adı, biçim (WAV, FLAC, MP3), kalite (32-bit float / 24-bit / 16-bit ya da 320 / 192 / 128 kbps), örnekleme hızı (44.1 / 48 kHz) ve kayıt yeri. Ad kendiliğinden gelir, örneğin `Semicenk - Kalpsiz (vocal - 75BPM)`.

## Klasörler

| Klasör | İçerik |
|---|---|
| `Belgeler\ANAR Sound\cache` | Ayrılmış stemler ve araç sonuçları |
| `Belgeler\ANAR Sound\models` | İndirilen modeller |
| `Belgeler\ANAR Sound\Exports` | Varsayılan dışa aktarma yeri |
| `Belgeler\ANAR Sound\Projects` | Proje dosyaları |

Emeği geçenlerin tam listesi programda **Proje > Emeği geçenler** altında.
