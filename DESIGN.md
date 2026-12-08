# ANAR Sound · Tasarım dili: "Kağıt"

Program basılı bir nota kâğıdı gibi durur: kırık beyaz kâğıt, mürekkep siyahı yazı, bölümleri kutular değil ince çizgiler ayırır. Renk az kullanılır ve bir anlam taşır. Bu dosya bütün ekranların ortak kuralıdır; bir bölüm tasarlanırken buradaki değerlerin dışına çıkılmaz, çıkmak gerekirse önce bu dosya güncellenir.

## 1. İlkeler

1. **Kâğıt, kutu değil.** Bölümler ince çizgilerle ve boşlukla ayrılır. Kart içinde kart, gölge, cam efekti, gradyan yok.
2. **Renk bir şey söyler.** Mürekkep tonları her şeyi taşır. Vurgu rengi (zinober) yalnızca: birincil eylem, değiştirilmiş değer (yeni BPM, yeni ton), etkin "sustur" durumu. Stem renkleri yalnızca stemi tanıtmak için.
3. **Rakam okunur.** Süre, BPM, dB, yüzde her zaman eşit genişlikli rakamla (tabular) yazılır, kıpırdamaz.
4. **Sakin.** Hareket yalnızca durum değişince, kısa ve hafif (bkz. 7). Sürekli yanıp sönen, nabız atan bir şey yok.
5. **Açık tema esastır**, koyu tema aynı kuralların ters çevrilmiş halidir.

## 2. Renkler

Değerler `studio/theme.py` içindeki tek tabloda tutulur; kodda sabit renk yazılmaz.

| Token | Açık | Koyu | Kullanım |
|---|---|---|---|
| `paper` | `#F6F3EC` | `#171614` | Pencere zemini |
| `sheet` | `#FFFDF8` | `#1F1D1A` | Açılan pencereler, menüler, giriş kutuları |
| `ink` | `#1C1B19` | `#ECE8E0` | Ana yazı, birincil çizgiler, oynatma çizgisi |
| `soft` | `#6E6A62` | `#A39E94` | İkincil yazı, etiketler (4.8:1 / 6.8:1) |
| `faint` | `#B9B1A1` | `#4A463F` | Pasif öğe, susturulmuş dalga formu (yazı için kullanılmaz) |
| `rule` | `#DDD7CB` | `#34312C` | Ayırıcı ince çizgiler |
| `accent` | `#C2412D` | `#E0644E` | Birincil düğme, değişen değer, etkin M (4.6:1 / 5.3:1) |
| `on-accent` | `#FFFFFF` | `#171614` | Vurgu zemininde yazı |
| `focus` | `accent` | `accent` | Klavye odağı halkası, 2 px |

**Stem mürekkepleri** (dalga formu ve küçük renk işareti; hepsi yazı olarak da okunur):

| Stem | Açık | Koyu |
|---|---|---|
| Vokal, ana vokal | `#B23A48` | `#E07A86` |
| Arka vokal | `#8A4D63` | `#CE98AB` |
| Davul | `#94621B` | `#D9A453` |
| Bas | `#2E4C80` | `#8FA8DA` |
| Gitar | `#66651F` | `#C2C06A` |
| Piyano | `#6B3F6A` | `#C69BC4` |
| Diğer | `#3F6B5C` | `#86BBA7` |
| Metronom | `soft` | `soft` |

## 3. Yazı

- **Figtree** (400, 500, 600): bütün arayüz.
- **Outfit** (500, 600): yalnızca şarkı adı, pencere ve bölüm başlıkları.
- İkisi de düz, süssüz sans; başlık ile gövde ağırlıkla ve boyla ayrılır.
- Rakamlar her yerde `tabular`.
- Büyük harfle yazılmış, harf aralığı açılmış etiket yok; etiketler cümle düzeninde, bir boy küçük.
- Fontlar program içinde gelir (OFL lisansı), sistemde kurulu olması gerekmez.

| Rol | Boy / ağırlık |
|---|---|
| Proje adı (üst çubuk) | Outfit 21 / 600 |
| Şarkı adı (şarkı kartı) | Figtree 15 / 600 |
| Boş ekran başlığı | Outfit 30 / 500 |
| Pencere başlığı | Outfit 22 / 500 |
| Büyük değer (kart: tempo, ton, başlangıç) | Figtree 24 / 500, tabular |
| Süre (üst çubuk) | Figtree 26 / 500, tabular |
| Gövde, düğme | Figtree 14 / 400 (düğme 500) |
| Etiket | Figtree 12 / 400, `soft` |
| Cetvel | Figtree 11 / 400, `soft`, tabular |

## 4. Ölçüler

- Aralık ölçeği: 4, 8, 12, 16, 24, 32, 40 px.
- Pencere kenar boşluğu: 40 px. Kanal yüksekliği: 76 px.
- Kontrol sütunu genişliği: 260 px.
- Köşe: düğme ve kutularda 2 px. Daire yalnızca oynat tuşunda. Bölümlerde köşe yok.
- Çizgi: 1 px `rule`. Güçlü ayrım gerekirse 1 px `ink`.
- Tıklanabilir alan en az 30 × 30 px, ana kontroller 36 px ve üzeri.

## 5. Bileşenler

| Bileşen | Görünüm |
|---|---|
| Birincil düğme | `accent` zemin, `on-accent` yazı, 500. Bir ekranda tek bir tane. |
| İkincil düğme | Zemin yok, 1 px `ink` çerçeve. |
| Metin düğmesi | Yalnızca yazı (`ink` ya da `soft`); üst çubuk menüsü. |
| İkon düğmesi | 30 px kare, zemin yok, üstüne gelince `rule` zemin. İkonlar Phosphor "regular". |
| M / S | 30 px kare, 1 px `rule` çerçeve. Etkin M: `accent` zemin. Etkin S: `ink` zemin, `paper` yazı. |
| Sürgü (ses, pan) | 2 px `rule` hat, dolu kısım `ink`, 10 px kare tutamak. |
| dB / sayı kutusu | `sheet` zemin, 1 px `rule`, sağa yaslı tabular rakam. |
| Açılır liste | Sayı kutusuyla aynı, sağda ince ok. |
| Anahtar (aç/kapa) | 36 × 20, kapalı `rule`, açık `ink`. |
| İlerleme | 2 px `rule` hat, dolan kısım `ink`; başında "%42" yazısı. |
| Uyarı kutusu | `sheet` zemin, solda değil üstte 1 px `accent` çizgi, `ink` yazı. |

## 6. Dalga formu ve zaman

- Dalga formu dolu, stemin mürekkebiyle. Duyulmayan stem `faint`.
- Tempo/tonu henüz işlenmemiş stem: `faint` ve üstünde tek satır açıklama.
- Oynatma çizgisi 1 px `ink`. Vuruş çizgileri `rule`, ölçü başları `faint`.
- Cetvel: `soft` rakamlar, kısa `rule` çentikler.

## 7. Hareket

Hafif ve kısa; ağır işlem yapmaz. Süreler: hızlı 120 ms, normal 180 ms, yavaş 280 ms; yumuşak bitiş (ease-out). Windows'ta "Animasyonları göster" kapalıysa hareket yok. Kod: `studio/motion.py`.

| Yer | Hareket |
|---|---|
| Menüler, açılır listeler, Tempo / Ton / Başlangıç pencereleri | Belirerek 4 px aşağı süzülür (140 ms) |
| Pencereler (parça seçimi, dışa aktar, ilerleme, Araç Paneli, uyarılar) | Belirir (180 ms) |
| Ton listesinden seçim | Pencere solarak kapanır, karttaki değer yeniden belirir |
| Kalite / Performans, WAV / FLAC / MP3, 44.1 / 48 kHz | Mürekkep blok seçilene kayar (180 ms) |
| Aç / kapa anahtarları | Topuz kayar, zemin rengi geçiş yapar |
| Değişen değer (BPM, ton, başlangıç) | Yeni değer belirir |
| Yeni şarkı | Şarkı bölümü belirir (280 ms) |
| Dosya sürükleme alanı | Belirir, bırakınca ya da çıkınca söner |
| İlerleme çizgileri | Yeni değere kayar, sıçramaz |
| Tema değişimi | Eski görünüm yeni temanın üstünde solar (280 ms) |
| Araç Paneli'nde araç değişimi | Sağdaki açıklama yeniden belirir |

Yer değiştiren büyük hareket, zıplama, sürekli dönen ya da nabız atan öğe yok.

## 8. Yapılmayacaklar

Gradyan, gölge, cam/bulanıklık, kart içinde kart, solda renkli şerit, emoji, büyük harfli etiket, yanıp sönen nokta, bir ekranda birden fazla vurgu rengi, uydurma sayı veya örnek veri.

## 9. Ekranlar (seçilen tasarımlar)

Tasarım tuvali: "Stem Studio · Tasarım yönleri" (Claude Design). Her bölümde seçilen:

1. **Üst çubuk (B):** İki satır. Üstte logo ve "ANAR Sound", metin menüsü (Şarkı ekle, Proje, Dışa aktar, Araç Paneli), ince ayırıcı, proje adı (Outfit 21/600, uzunsa sonu "…"), sağda Kalite / Performans. Altta oynatma tuşları (oynat 44 px yuvarlak), düzenlenebilir büyük süre, ince çizgi ve yuvarlak tutamaklı konum çubuğu, yakınlaştırma, Ana ses. Alt kenar 1 px `ink`.
2. **Şarkı kartı (C):** Solda şarkı adı ve stem sayısı, ardından Tempo / Ton / Başlangıç büyük değerleri; tıklayınca küçük düzenleme penceresi açılır. Değişen değer `accent`. Sağda durum çizgisi, "N değişiklik uygulanmadı", Sıfırla, Uygula ve ikon tuşları.
3. **Kanal (B):** 76 px. Renk işareti ve ad; altında dB yazısı (tıklayınca yazılır) ve 0 dB çentikli sürgü; sağda 30 px pan düğmesi, M, S. Sağ tık: kanalı dışa aktar.
4. **Dalga formu:** Uzakta tek renk, pürüzsüz dolu zarf, zemin kâğıt. 40 saniye ve daha yakında şerit stemin açık tonunu alır, üstte 14 px koyu bant, dalga örneklerden çizilir ve canlı tonda, ortada ince sıfır çizgisi. Sol / sağ ayrımı yok.
5. **Araç Paneli (B):** Ayrı pencere. Solda "Vokal" ve "Analiz ve çalma" grupları, her satırda durum (Açık / Kapalı / Kurulu değil) ve anahtar; sağda Outfit başlık, açıklama, "Nasıl kullanılır", seçenekler, üst kenarı `accent` uyarı kutusu.
6. **Pencereler:** Parça seçimi (üç seçenek alt alta, "Kendim seçeyim"de onay kutuları; seçili kutu düz `ink` dolgu, tik yok), Dışa aktar (biçim ve örnekleme yan yana düğmeler), İlerleme ve Tamamlandı (büyük yüzde, kalan süre, 2 px çizgi).
7. **Boş ekran (A):** Ortada `sheet` zeminli bırakma alanı ve Şarkı ekle; altında son projeler. Dosya sürüklenince alan 2 px `accent` çerçeveyle "Bırak, eklensin" der. Açılışta ayrı süreçte çalışan açılış penceresi adımları gösterir.
8. **Logo ve kurulum:** Logo "Dilim": dört banda bölünmüş daire, ikinci bant `accent` ve sağa kaymış. Uygulama ikonu kâğıt zeminde bu işaret. Kurulum programı Windows pencereleri; solda ve üstte kâğıt renginde logolu görseller.

## 10. Açılış ekranı

Program açılınca hangi stüdyonun kullanılacağı sorulur. Bu ekran iki stüdyodan da ayrı, kendi temasıyla durur. Tasarım tuvali: "Mix & Master Studio · Tasarım yönleri", seçilen: "Açılış ekranı · seçilen".

| Token | Değer | Kullanım |
|---|---|---|
| `paper` | `#273338` | Zemin |
| `sheet` | `#2F3F44` | Stüdyo kartları |
| `ink` | `#EEF0E6` | Ana yazı (11.3:1) |
| `soft` | `#B2BDAE` | İkincil yazı, etiketler (6.7:1) |
| `rule` | `#41554F` | Ayırıcı çizgiler |
| `accent` | `#9CB080` | Simgeler, seçili kartın çerçevesi, "Aç" (5.5:1) |
| `on-accent` | `#1D2629` | Vurgu zemininde yazı |

Kaynak palet: colorhunt.co/palette/9cb0806187642b5748273338 ("Orman").

- İki büyük kart: Stem Studio ve Mix & Master Studio. Köşe 12 px; etiket hapları tam yuvarlak.
- Simgeler Phosphor: Stem Studio `stack` (duotone), Mix & Master `equalizer` (light), 72 px, `accent` renginde.
- "Aç" düğmesinin zemini ve çerçevesi yok. İmleç kartın üzerine gelince ya da kart klavye odağı alınca yazı `accent` olur ve etrafında yumuşak bir gölge belirir: `0 0 0 1px` %45 `accent`, `0 6px 20px` %35 siyah, `0 0 18px` %22 `accent`; 180 ms. **Gölge yalnızca bu ekranda kullanılır**; 8. bölümdeki "gölge yok" kuralı stüdyolar için geçerlidir.
- Altında son projeler; en altta bilgi satırı: stüdyolar arasında üst çubuktaki geçişle dilediğin zaman dolaşılabilir.
