# biomed-data-scout

Açık bilimsel veri setlerini her gün tarayan, yenileri akademik ölçütlerle değerlendirip haber veren ve araştırma hedefini söylediğinde sana uygun veri setleriyle çalışma önerileri sunan bir AI agent.

[English README](README.md)

**API anahtarı gerekmez.** Projeyi [Claude Code](https://claude.com/claude-code)'da açarsın, kendi Claude hesabınla çalışır.

## Başlangıç

Gerekenler: Claude Code'u kapsayan bir Claude planı ve Python 3.11+ (ya da [uv](https://docs.astral.sh/uv/)).

```bash
git clone https://github.com/Atakanisik/dataset-scout.git biomed-data-scout
cd biomed-data-scout
claude
```

Sonra hedefini yaz:

```
/find-datasets Giyilebilir EMG ile kas yorgunluğunu denekten bağımsız tahmin etmek istiyorum
```

ya da kategorilerindeki yenileri taratmak için:

```
/daily-scan
```

Aklında belli bir veri seti varsa linkini, DOI'sini veya adını ver:

| Komut | Ne verir |
|---|---|
| `/check-usability PTB-XL` | Veri seti var mı, dosyalarından ölçülen kalitesi, ne için kullanılabilir ve kullanılamaz |
| `/check-history PTB-XL` | Ne zaman yayımlandı ve değişti, kimler kullandı, ne sordular, ne buldular |
| `/create-idea PTB-XL` | Literatürde açık kalan boşluklar için, mevcut çalışmalarla sınanmış yeni araştırma fikirleri |

Aklındakini de ekleyebilirsin: `/check-usability PTB-XL aritmi sınıflandırmak istiyorum`, `/create-idea PTB-XL yüksek lisans tezi düzeyinde`.

Her biri dosyaları ve makaleleri okuduğu için yaklaşık 5-15 dakika sürer.

Gerçek denemelerden çıkan, içeriği değiştirilmemiş raporlar: [PTB-XL'in kullanılabilirliği](examples/check-usability-PTB-XL.tr.md), [BUS-BRA'nın tarihçesi](examples/check-history-BUS-BRA.md) (İngilizce), [demans EEG'si için fikirler](examples/create-idea-dementia-EEG.md) (İngilizce).

Komut yerine düz cümleyle de sorabilirsin. **Hangi dilde yazarsan rapor o dilde gelir.** Sabit başlıklar İngilizce ve Türkçe var; diğer dillerde başlıklar İngilizce kalır. Gerekli paketler ilk çalıştırmada `.venv` klasörüne kurulur. Raporlar `reports/` altına yazılır.

Claude masaüstü uygulamasında veya [claude.ai/code](https://claude.ai/code)'da da çalışır. Bulutta önce [ağ iznini](#bulutta-ağ-izni) açman gerekir.

Kullanım, senin Claude planının limitinden düşer. Çok kayıt çıkan günlerde `/daily-scan en fazla 15 kayıt` diyerek sınırlayabilirsin; kalanlar sonraki çalıştırmada sıraya girer.

## Ne yapar?

**Hedefini söylersin, araştırır.** Raporda şunlar olur:
- **Son 6 ayda yayımlanan** uygun veri setleri ve ayrı başlıkta **daha eski ama uygun** olanlar
- Her veri setinin içeriği, hedefe uygunluğu, güçlü yönleri ve sınırlılıkları
- Çalışma önerileri: araştırma sorusu, hipotez, yöntem, doğrulama planı, literatürdeki yeri, riskler
- Kaynakça ve taramanın sınırları

**Yeni çıkanları tarar.** `config.yaml` içindeki kategorilerde yeni çıkan veri setlerini bulur, 12 puan üzerinden değerlendirir, çalışmaya değer olanları öne alıp kategorilere göre düzenler. Bir kez bildirilen veri seti yeniden bildirilmez.

**Tek bir veri setini inceler.**
- *Kullanılabilirlik:* Etiket kalitesi, ölçek, veri sızıntısına karşı güvenlik gibi sekiz boyutu puanlar; her birinin dosyalarda mı görüldüğünü yoksa yalnızca kaynağın beyanı mı olduğunu yazar. Eksik değerler, yinelenenler, sınıf sayıları, kişi başına kayıt ve hazır bölmelerin aynı kişiyi iki tarafa koyup koymadığı tablolardan ölçülür. Büyük arşivlerin içine indirmeden bakılır.
- *Tarihçe:* Sürümler, kullanan çalışmaların soruları ve bulguları, sonuçların çeliştiği yerler, kimsenin sormamış göründüğü sorular.
- *Fikirler:* Biyomedikal ve elektrik-elektronik mühendisliği, sinyal ve görüntü işleme ve yapay zekâ uzmanı gibi çalışır. Her fikir dayandığı mekanizma, yöntem, değerlendirme, en yakın çalışma, riskler ve ilk adımla gelir. Zaten yapılmış olduğu anlaşılan fikirler de listelenir.

Aramayı ve denetimi projedeki Python programı, okuyup değerlendirmeyi Claude yapar.

## Yanlış bilgiye karşı önlemler

- Veri seti adı, tarihi, lisansı ve linki ile kaynakça bilgileri **yapay zekâdan değil, kaynağın kendi kaydından** yazılır.
- "Son 6 ay" ayrımını Claude değil, kaydın tarihi belirler. Tarihin ne anlama geldiği (ilk yayın, yeni sürüm, güncelleme) yanında yazar.
- Claude her veri seti için kayıttan birebir alıntı vermek zorundadır; alıntı kayıtta yoksa rapor geri çevrilir.
- Yalnızca gerçekten bulunan makalelere atıf yapılabilir.
- Tarihçede bulgu olarak verilen her sayı o makalenin metninde geçmek zorundadır; tam metnin mi yoksa yalnızca özetin mi okunduğu yazar.
- Bir fikir, yenilik için listelenen aramalar gerçekten yapılmış ve en yakın makaleler açılmışsa kabul edilir.
- Taranamayan kaynak raporda açıkça belirtilir.

**Sınırları:** `/find-datasets` ve `/daily-scan` açıklamaları ve özetleri okur, veri dosyalarını açmaz. Tek veri seti inceleyen üç komut dosya listelerini, tabloları ve metin dosyalarını da okur ama sinyallerin ve görüntülerin kendisini incelemez. Erişim izni isteyen dosyalar ve tam metni açık olmayan makaleler ona da kapalıdır. "Yeni" demek, listelenen aramalarda bulunmadı demektir; hiç yapılmamış demek değildir. Bu denetimler uydurma kaynağı engeller ama yorumun doğruluğunu garanti etmez. Bir çalışmaya başlamadan önce veri setini ve atıfları kendin kontrol et.

## Kaynaklar

| Kaynak | Not |
|---|---|
| PhysioNet, OpenNeuro, Mendeley Data, Zenodo, Figshare, Hugging Face | Anahtar gerekmez |
| DataCite | Anahtar gerekmez. Dryad, Dataverse, OSF ve üniversite arşivleri gibi depoları kapsar |
| Kaggle | Ücretsiz anahtar gerekir. Yalnızca son güncelleme tarihini verir |
| Europe PMC, OpenAlex | Literatür taraması için |

## Her gün kendiliğinden

Claude'un bulutta çalışan zamanlanmış görevleriyle (araştırma önizlemesinde, Pro ve üstü planlarda) bilgisayarın kapalıyken de tarar:

1. Bu depoyu kendi GitHub hesabına **fork**'la. Raporlar oraya yazılır; herkese açık bir fork'ta raporları herkes görür.
2. [claude.ai/code/routines](https://claude.ai/code/routines) sayfasında yeni bir görev oluştur, fork'unu seç, sıklığı günlük yap.
3. Talimat olarak şunu yaz:

   > daily-scan skill'ini çalıştır, raporu Türkçe yaz. Bitince yeni raporu ve data/seen.json dosyasını commit'leyip doğrudan main dalına gönder. Çalışmaya değer bulduklarını özetle.

4. Seçtiğin bulut ortamında aşağıdaki ağ iznini aç ve görevi bir kez elle çalıştırıp dene.

"Main dalına gönder" kısmı önemli: belirtilmezse Claude ayrı bir dala gönderir, `data/seen.json` ana dala ulaşmaz ve aynı veri setleri ertesi gün yeniden bildirilir.

### Bulutta ağ izni

Bulut ortamları varsayılan olarak veri depolarına erişemez. Ortam ayarlarında **Network access: Limited** seçiliyken **Allowed domains** alanına şunları ekle:

```
physionet.org
openneuro.org
data.mendeley.com
zenodo.org
api.figshare.com
huggingface.co
api.datacite.org
www.kaggle.com
www.ebi.ac.uk
api.openalex.org
```

Tek veri seti inceleyen komutlar dosyaların içine bakabilsin diye, dosyaların durduğu sunucuları da ekle:

```
physionet-open.s3.amazonaws.com
s3.amazonaws.com
prod-dcd-datasets-public-files-eu-west-1.s3.eu-west-1.amazonaws.com
ndownloader.figshare.com
44c1cec316ec56bca76dfd65d2882b20.r2.cloudflarestorage.com
us.aws.cdn.hf.co
```

**Allow package managers** işaretli kalsın. Kendi bilgisayarında bu ayar gerekmez.

## Claude olmadan

Arama kısmı tek başına, ücretsiz çalışır. Değerlendirme ve öneri içermez:

```bash
python3 scout.py sources                           # kaynaklar çalışıyor mu?
python3 scout.py search "surface EMG" --days 30
python3 scout.py scan --no-llm                     # kategorili yeni veri seti listesi
```

Windows'ta `python3` yerine `python` yaz. Kaggle için `KAGGLE_API_TOKEN` (ya da `KAGGLE_USERNAME` ve `KAGGLE_KEY`) ortam değişkenini tanımla. OpenAlex sınırına takılırsan `OPENALEX_API_KEY` ekleyebilirsin.

### İsteğe bağlı: API anahtarıyla

Claude Code yerine [Claude Console](https://platform.claude.com) anahtarıyla da çalışır; kullanım token başına ücretlidir:

```bash
pip install -e ".[api]"
export ANTHROPIC_API_KEY=...
scout ask "hedefin" --lang tr
scout scan --lang tr
```

Depoda **Settings → Secrets and variables → Actions** altına `ANTHROPIC_API_KEY` eklersen `.github/workflows/daily.yml` her gün 07:17'de (Türkiye) tarar ve sonucu `config.yaml` içindeki `language` dilinde GitHub issue'su olarak açar. Bunu zamanlanmış görevle birlikte kullanma, aynı işi iki kez yapar. Anahtar yoksa bu iş hiçbir şey yapmaz.

## Kategoriler

| Kategori | Alt bölünme |
|---|---|
| EMG ve hareket, EKG ve kalp, EEG ve beyin, giyilebilir sensör ve PPG | yok |
| Radyoloji | Modalite (röntgen, BT, MR, ultrason, mamografi, nükleer tıp) → vücut bölgesi |
| Patoloji | Doku tipi |
| Diğer tıbbi görüntüler (göz dibi, OCT, dermoskopi, endoskopi...) | yok, toplu liste |

Günlük rapor bu ağaca göre başlıklara ayrılır. PET/BT gibi birden çok modalite içeren setler "Modalite: birden çok" altında toplanır. Sınıflamayı Claude yapar; `--no-llm` ile çalıştırıldığında anahtar kelimeye göre kabaca yapılır.

"Veri seti" diye yüklenmiş PDF makaleler, derlemeler, olgu sunumları ve tıbbi olmayan görüntüler (fosil BT'si, malzeme analizi) baştan elenir. Mikro-BT de bu yüzden radyolojiye girmez.

## Kendi alanına uyarlama

`config.yaml` dosyasında kategori ekle veya değiştir:

```yaml
categories:
  respiratory:
    name: Solunum sesleri
    queries: ["lung sound", "respiratory sound"]          # kaynaklara gönderilen aramalar
    keywords: ["lung sound", "respiratory sound", "wheez"] # sonuçta geçmesi gereken ifadeler
    context: ["patient", "clinical"]                      # isteğe bağlı: bunlardan biri de geçmeli
    exclude: ["canine"]                                   # geçerse sonuç atılır
    axes:                                                 # isteğe bağlı: raporda alt başlıklar
      - name: Hastalık
        values:
          Astım: ["asthma"]
          KOAH: ["copd"]
```

Bir veri seti birden çok kategoriye uyarsa listede önce gelenin altında gösterilir, diğerleri yanında yazar.

## Sınırlar

- `scan.max_evaluate` günde en çok kaç veri setinin değerlendirileceğini belirler. Aşanlar kaybolmaz, ertesi güne kalır. Hazır kategorilerle günde ortalama 40 kadar yeni kayıt çıkıyor (Aralık 2026 ölçümü, Kaggle hariç).
- İlk tarama yalnızca son 3 güne bakar, sonraki günlerde pencere `scan.days` kadar genişler. Daha eski veri setleri için hedefini sor.
- Hedefin ve bulunan kayıtlar Claude'a gönderilir. Gizli araştırma fikirleri için kendi hesabının veri saklama ayarlarını hesaba kat.

## Geliştirme

```bash
pip install -e ".[dev]"
pytest
```

Yeni kaynak eklemek için `src/biomed_data_scout/sources/` altında `Source` sınıfından türet ve `sources/__init__.py` listesine ekle. Yeni rapor dili için `src/biomed_data_scout/i18n.py` içine bir tablo ekle.

## Lisans

MIT. Bulunan veri setlerinin lisansları kendilerine aittir; kullanmadan önce kontrol et.
