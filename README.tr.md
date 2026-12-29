# biomed-data-scout

Açık bilimsel veri setlerini her gün tarayan, yenileri akademik ölçütlerle değerlendirip haber veren ve araştırma hedefini söylediğinde sana uygun veri setleriyle çalışma önerileri sunan bir AI agent.

[English README](README.md)

**API anahtarı gerekmez.** Projeyi [Claude Code](https://claude.com/claude-code)'da açarsın, kendi Claude hesabınla çalışır.

## Başlangıç

Gerekenler: Claude Code'u kapsayan bir Claude planı ve Python 3.11+ (ya da [uv](https://docs.astral.sh/uv/)).

```bash
git clone https://github.com/Atakanisik/biomed-data-scout.git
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

Aramayı ve denetimi projedeki Python programı, okuyup değerlendirmeyi Claude yapar.

## Yanlış bilgiye karşı önlemler

- Veri seti adı, tarihi, lisansı ve linki ile kaynakça bilgileri **yapay zekâdan değil, kaynağın kendi kaydından** yazılır.
- "Son 6 ay" ayrımını Claude değil, kaydın tarihi belirler. Tarihin ne anlama geldiği (ilk yayın, yeni sürüm, güncelleme) yanında yazar.
- Claude her veri seti için kayıttan birebir alıntı vermek zorundadır; alıntı kayıtta yoksa rapor geri çevrilir.
- Yalnızca gerçekten bulunan makalelere atıf yapılabilir.
- Taranamayan kaynak raporda açıkça belirtilir.

**Sınırı:** Agent açıklamaları ve makale özetlerini okur, veri dosyalarını açıp incelemez. Bu denetimler uydurma kaynağı engeller ama yorumun doğruluğunu garanti etmez. Bir çalışmaya başlamadan önce veri setini ve atıfları kendin kontrol et.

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
