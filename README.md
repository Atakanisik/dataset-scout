# dataset-scout

Açık bilimsel veri setlerini her gün tarayan, yenileri akademik ölçütlerle değerlendirip haber veren ve araştırma hedefini söylediğinde sana uygun veri setleriyle çalışma önerileri sunan bir AI agent.

*An AI agent that scans open scientific data repositories daily, triages new datasets, and proposes evidence-backed studies for your research goal. Reports are in Turkish.*

## Ne yapar?

**Hedefini söylersin, araştırır:**

```bash
scout ask "Giyilebilir EMG ile kas yorgunluğunu denekten bağımsız tahmin etmek istiyorum"
```

Raporda şunlar olur:
- **Son 6 ayda yayımlanan** uygun veri setleri ve ayrı başlıkta **daha eski ama uygun** olanlar
- Her veri setinin içeriği, hedefe uygunluğu, güçlü yönleri ve sınırlılıkları
- Çalışma önerileri: araştırma sorusu, hipotez, yöntem, doğrulama planı, literatürdeki yeri, riskler
- Kaynakça ve taramanın sınırları

**Her gün kendiliğinden tarar:** GitHub Actions, `config.yaml` içindeki kategorilerde yeni çıkan veri setlerini bulur, 12 puan üzerinden değerlendirir ve sonucu bir GitHub issue'su olarak açar. Depoyu izliyorsan (Watch) bildirimi GitHub'dan alırsın.

## Yanlış bilgiye karşı önlemler

- Veri seti adı, tarihi, lisansı ve linki ile kaynakça bilgileri **modelden değil, kaynağın kendi kaydından** yazılır.
- "Son 6 ay" ayrımını model değil, kaydın tarihi belirler. Tarihin ne anlama geldiği (ilk yayın, yeni sürüm, güncelleme) yanında yazar.
- Model her veri seti için kayıttan birebir alıntı vermek zorundadır; alıntı kayıtta yoksa rapor geri çevrilir.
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

## Kurulum

Python 3.11 veya üstü gerekir.

```bash
pip install -e .
scout sources                      # kaynaklar çalışıyor mu?
scout search "surface EMG" --days 30   # modelsiz, ücretsiz arama
```

`ask` ve değerlendirmeli `scan` için [Claude Console](https://platform.claude.com)'dan bir API anahtarı gerekir:

```bash
export ANTHROPIC_API_KEY=...
scout ask "hedefin"
scout scan                         # --no-llm ile değerlendirmesiz ve ücretsiz
```

Kaggle için `KAGGLE_API_TOKEN` (ya da `KAGGLE_USERNAME` ve `KAGGLE_KEY`) tanımla. OpenAlex sınırına takılırsan `OPENALEX_API_KEY` ekleyebilirsin.

### Günlük taramayı GitHub'da açmak

1. Depoda **Settings → Secrets and variables → Actions** altına `ANTHROPIC_API_KEY` ve istersen `KAGGLE_API_TOKEN` ekle.
2. **Actions** sekmesinde "Günlük tarama"yı bir kez elle çalıştırıp dene.

Tarama her gün 07:17'de (Türkiye) başlar; saati `.github/workflows/daily.yml` içinden değiştirebilirsin. API anahtarı eklemezsen veri setleri değerlendirilmeden listelenir.

## Kendi alanına uyarlama

`config.yaml` dosyasında kategori ekle veya değiştir:

```yaml
categories:
  solunum:
    name: Solunum sesleri
    queries: ["lung sound", "respiratory sound"]          # kaynaklara gönderilen aramalar
    keywords: ["lung sound", "respiratory sound", "wheez"] # sonuçta geçmesi gereken ifadeler
    exclude: ["canine"]                                   # geçerse sonuç atılır
```

## Maliyet

API kullanımı token başına ücretlidir ve anahtarın sahibinden alınır. Her çalıştırma sonunda kullanılan token sayısı yazılır. Sınırlar `config.yaml` içinde: `scan.max_evaluate` günde kaç veri setinin değerlendirileceğini, `ask.max_steps` agent'ın en fazla kaç adım atacağını belirler. Sınırı aşan veri setleri kaybolmaz, ertesi güne kalır.

Varsayılan model (Claude Opus 5.6) istekleri 30 gün saklar. Gizli araştırma fikirlerini hedef olarak yazarken bunu hesaba kat.

## Geliştirme

```bash
pip install -e ".[dev]"
pytest
```

Yeni kaynak eklemek için `src/dataset_scout/sources/` altında `Source` sınıfından türet ve `sources/__init__.py` listesine ekle.

## Lisans

MIT. Bulunan veri setlerinin lisansları kendilerine aittir; kullanmadan önce kontrol et.
