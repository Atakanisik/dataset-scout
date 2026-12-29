# Veri setinin kullanılabilirliği

**[PTB-XL, a large publicly available electrocardiography dataset](<https://physionet.org/content/ptb-xl/1.0.3/>)**

`physionet` · 2020-04-17 (yayın), yeni sürüm 2022-11-09 · lisans: Creative Commons Attribution 4.0 International Public License · erişim: Open · boyut: 3.0 GB

Kaynakta bulunduğu tarih: 2026-12-29.

**Karar: dikkatle kullanılabilir** · kalite 18/24

PTB-XL, 10 saniyelik klinik 12 derivasyonlu EKG'lerden ve bunlara atanmış SCP-ECG ifadelerinden oluşan açık bir veri setidir. Aritmi sınıflandırma modeli eğitmek için uygundur; ancak yalnızca yeterli örneği olan sınıflarda: sinüs ritmi, atriyal fibrilasyon (AFIB), sinüs taşikardisi, sinüs bradikardisi, sinüs aritmisi ve sınırlı ölçüde pacemaker ritmi. Atriyal flutter ve supraventriküler taşikardiler çok azdır; ventriküler taşikardi ve ventriküler fibrilasyon için etiket hiç yoktur. En büyük çekince, ritim etiketlerinin bir bölümünün insan onayının belgelenmemiş olması ve bazı etiketlerin cihaza göre çok farklı sıklıkta kullanılmasıdır.

**İçerik:** Kayıtlar Schiller AG cihazlarıyla 1989-1996 arasında alınmış, 10 saniyeye kırpılmış 12 derivasyonlu klinik EKG'lerdir \[P1\]. Etiketler tanı, biçim (form) ve ritim ifadeleri olarak üç gruba ayrılır; ritim grubunda 12 ifade vardır: SR, AFIB, STACH, SARRH, SBRAD, PACE, SVARR, BIGU, AFLT, SVTAC, PSVT, TRIGU. Erken atımlar (PAC, PVC) ve AV bloklar (1AVB, 2AVB, 3AVB) ritim grubunda değil, diğer gruplardadır. Bir kayıt birden çok etiket taşıyabilir. Tabloda ayrıca hasta kimliği, yaş, cinsiyet, merkez, cihaz, sinyal kalitesi notları, insan onayı bilgisi ve hazır 10 kat (strat\_fold) bulunur.

## Ne için kullanılabilir

### Ritim sınıflandırması; hedef: scp\_codes içindeki SR, AFIB, STACH, SBRAD, SARRH ve temkinle PACE

**Neden:** Bu sınıfların her birinde 230'dan fazla hasta vardır ve sınıflar on kata dengeli dağılmıştır.

**Nasıl:** Çok etiketli (multi-label) model kurun. Kat 1-8 eğitim, 9 doğrulama, 10 test olsun. Sınıf başına AUROC, AUPRC ve F1 değerlerini hasta düzeyinde bootstrap güven aralığıyla verin. Yalnızca kalp hızı ve RR düzensizliğini kullanan basit bir modelle karşılaştırın.

### Atriyal fibrilasyon saptama; hedef: AFIB var/yok

**Neden:** AFIB 1245 hastada bulunur ve test katında 152 kayıt vardır. Bu veriyle AFIB için yüksek iç başarı bildirilmiştir; aynı çalışma dış doğrulamanın gerekli olduğunu yazar \[P30\].

**Nasıl:** Negatif gruba yalnızca normal kayıtları değil, sinüs aritmisi ve erken atımlı kayıtları da alın. AFLT'yi ayrı raporlayın. Duyarlılık, özgüllük ve AUPRC verin; başka bir kurumun verisinde yeniden eğitmeden test edin.

### Ventriküler erken atım içeren kaydı saptama; hedef: PVC var/yok (kayıt düzeyi)

**Neden:** PVC etiketi 1057 hastada vardır ve bütün cihaz gruplarında görülür.

**Nasıl:** Hazır hasta bazlı katları kullanın, AUPRC verin. Etiket atımın yerini göstermediğinden sonucu atım düzeyinde yorumlamayın.

### Etiket gürültüsü ve alan kayması (domain shift) yöntemlerini sınama; hedef: ritim etiketleri

**Neden:** İnsan onayı, cihaz ve merkez sütunları vardır; ritim etiketi hataları literatürde ölçülmüştür \[P22\].

**Nasıl:** Bir cihaz ailesini veya merkezi tümüyle dışarıda bırakarak test edin. İnsan onaylı kayıtlarla eğitilen modeli tüm kayıtlarla eğitilenle aynı test katında karşılaştırın.

## Ne için kullanılamaz

### Ventriküler taşikardi, ventriküler fibrilasyon veya kavşak (junctional) ritmi saptama

**Neden olmaz:** 71 ifadenin içinde bu ritimlere ait etiket yoktur. Model bunları öğrenemez ve sessizce başka bir sınıfa atar.

**Ne gerekir:** Bu ritimleri etiketlemiş başka bir veri seti gerekir.

### Atriyal flutter, SVTAC, PSVT, TRIGU, 2. ve 3. derece AV blok için güvenilir ayrı sınıflar

**Neden olmaz:** Test katında bu sınıfların her birinde en fazla 7 kayıt vardır; bir iki hata duyarlılığı büyük ölçüde değiştirir.

**Ne gerekir:** Aynı etiketleri taşıyan başka 12 derivasyonlu verilerle birleştirin. Sınıfları birleştirecekseniz (ör. AFIB+AFLT) bunu klinik gerekçeyle önceden belirleyin.

### Atım düzeyinde (beat-level) aritmi sınıflandırması veya aritminin zamanını bulma

**Neden olmaz:** Etiketler 10 saniyelik kaydın tümüne aittir; atım konumu ve atım türü verilmez.

**Ne gerekir:** Atım etiketli bir veri seti veya elle yapılacak yeni atım etiketleri gerekir.

### Giyilebilir cihaz, Holter veya sürekli izlem için doğrudan kullanım

**Neden olmaz:** Kayıtlar kısa, 12 derivasyonlu ve tek üreticinin eski cihazlarındandır. PTB-XL ile eğitilen bir tanı modelinin iki dış veri setinde makro AUC'si 0,920'den 0,670 ve 0,735'e düşmüştür; bu sonuç ritim değil tanı üst sınıfları içindir \[P37\].

**Ne gerekir:** Hedef cihazdan etiketli verilerle ince ayar ve bağımsız dış test gerekir.

### Klinik karar verdirecek bir aritmi tanı aracı iddiası

**Neden olmaz:** Referans, rapor temelli etikettir; ikinci onay bağımsız değildir \[P1\]. Veri geriye dönüktür.

**Ne gerekir:** Bağımsız çoklu kardiyolog etiketi ve ileriye dönük klinik doğrulama gerekir; bu veriyle giderilemez.

## Kalite

| Boyut | Puan | Dayanak | Gerekçe |
|---|---|---|---|
| dokümantasyon | 3/3 | literatürden | Kayıt cihazı, etiketleme adımları, ön işleme, sütunlar ve katların nasıl oluşturulduğu tanıtım makalesinde açıklanmıştır \[P1\]. Sürüm değişiklikleri dosyalarda satır satır verilmiştir. |
| etiket kalitesi | 2/3 | literatürden | Etiketler EKG raporlarından türetilmiştir; ikinci onay birinciden bağımsız değildir ve yazarlar yalnızca tek insan onayının savunulabileceğini belirtir \[P1\]. Değerlendiriciler arası uyum değeri okunan bölümlerde yoktur. Bağımsız bir çalışma ritim etiketlerinde hata oranını %1,86 olarak tahmin etmiştir \[P22\]. |
| eksiksizlik | 2/3 | dosyalarda görüldü | Kimlik, etiket, cihaz ve kat sütunlarında eksik yoktur, yinelenen satır bulunmamıştır. Boy ve kilo çoğu kayıtta eksiktir. Bilinen yinelenen kayıtlar son sürümlerde çıkarılmıştır. |
| ölçek | 2/3 | dosyalarda görüldü | Bağımsız hasta sayısı yüksektir ve AFIB için binden fazla hasta vardır. Buna karşın atriyal flutter 56, SVTAC 27, PSVT 24, 2. derece AV blok 11 hastayla sınırlıdır. |
| sinyal veya görüntü kalitesi | 2/3 | literatürden | Sinyaller 16 bit, 500 Hz ve 100 Hz olarak verilir; ancak özgün örnekleme 400 Hz'dir ve 500 Hz sürümü yeniden örneklemeyle elde edilmiştir \[P1\]. Gürültü ve kayma notları mevcuttur. 10 saniye, aralıklı aritmileri yakalamak için kısadır (kendi çıkarımım). |
| temsil gücü | 1/3 | dosyalarda görüldü | Kayıtların yaklaşık %93'ü üç merkezden gelir ve tüm cihazlar tek üreticinindir \[P1\]. Yaş ve cinsiyet dağılımı geniştir, fakat kayıtlar 1989-1996 dönemindendir. |
| veri sızıntısına karşı güvenlik | 3/3 | dosyalarda görüldü | Hasta, merkez ve cihaz sütunları vardır. Hazır katlar ölçüldü: hiçbir hasta birden fazla katta yer almıyor. |
| yeniden kullanım hakkı | 3/3 | kaynağın beyanı | Açık erişimlidir ve atıf koşullu açık lisansı vardır. Yayımlanması için etik kurul onayı alındığı makalede belirtilir \[P1\]. |

## Dosyalardan ölçülenler

- `üst düzey`: 8 dosya (4 txt, 2 csv, 1 (none), 1 py) · 2 klasör · 15.3 MB
- `records500`: 0 dosya · 22 klasör
- `records500/00000`: 1974 dosya (987 dat, 987 hea) · 113.5 MB
- `ptbxl_database.csv`: 21799 satır, 28 sütun · yinelenen satır: 0 · eksik değer: electrodes\_problems 99.9%, infarction\_stadium2 99.5%, pacemaker 98.7%, burst\_noise 97.2%, baseline\_drift 92.7%, extra\_beats 91.1% · patient\_id: 18869 farklı değer, en çok 10 satır (değer başına)
- `scp_statements.csv`: 71 satır, 13 sütun · yinelenen satır: 0 · eksik değer: rhythm 83.1%, CDISC Code 81.7%, DICOM Code 81.7%, form 73.2%, aECG REFID 67.6%, AHA code 47.9%
- `scp_codes` (satır/kişi): SR 16748/15035, NORM 9514/8896, ABQRS 3327/2729, IMI 2676/2355, ASMI 2357/2033, LVH 2132/1904, NDT 1825/1724, LAFB 1623/1465, AFIB 1514/1245, ISC\_ 1272/1116, PVC 1143/1057, IRBBB 1118/1049, STD\_ 1009/972, VCLVH 875/836, STACH 826/782, 1AVB 793/693, IVCD 787/749, SARRH 772/757, NST\_ 767/726, ISCAL 659/610, SBRAD 637/616, QWAVE 548/532, CRBBB 541/464, CLBBB 536/430, ILMI 478/416 …
- Bölme: `strat_fold`: 18869 kişi, birden fazla bölümde olan: 0
- `validated_by_human` (satır/kişi): True 16056/14451, False 5743/4524
- `site` (satır/kişi): 0.0 8940/7287, 1.0 6294/6007, 2.0 5075/4216, 3.0 576/519, 4.0 100/95, 5.0 58/57, 6.0 46/46, 8.0 43/42, 7.0 43/42, 9.0 38/34, 10.0 37/34, 11.0 33/31, 12.0 26/25, 14.0 26/26, 15.0 25/23, 13.0 24/24, 16.0 22/22, 17.0 20/19, 20.0 18/18, 21.0 18/18, 18.0 17/17, (missing) 17/17, 29.0 15/15, 26.0 15/14, 22.0 15/14 …

## Açıklama ile veri arasındaki farklar

- Kayıttaki açıklama etiketlemeyi en fazla iki kardiyoloğa dayandırır; tabloda ise kayıtların yaklaşık dörtte birinde validated\_by\_human değeri False'tur. Makale bu sütunun temkinli bir tahmin olduğunu belirtir \[P1\].
- Tanıtım makalesi 21837 kayıt ve 18885 hasta bildirir \[P1\]; güncel tabloda 21799 kayıt ve 18869 hasta vardır. Değişiklik dosyaları yinelenen kayıtların çıkarıldığını gösterir; bu nedenle eski sürümle elde edilen sonuçlar birebir karşılaştırılamaz.
- Yaş sütununda 300 değeri vardır; bu gerçek yaş değil, 89 yaş üstünü gizleyen koddur.
- PAC etiketinin yaklaşık %95'i AT-6 ailesindeki cihazlardadır; en çok kaydı olan CS100 cihazında yalnızca 6 PAC vardır. SVARR ise yalnızca iki cihazda görülür. Çıkarımım: etiketleme alışkanlığı cihaza veya döneme göre değişmiştir, dolayısıyla etiketin yokluğu her zaman bulgunun yokluğu demek değildir.

## Başlamadan önce

- Ritim etiketlerini olasılık değerine göre süzmeyin: ritim ifadelerinde bu değer 0 olarak kaydedilir \[P1\]. 'Olasılık \> 0' koşulu AFIB dahil ritim etiketlerini siler; anahtarın varlığına bakın.
- Hedef sınıf listesini baştan yazın. Yaygın kullanılan beş üst sınıf (NORM, MI, STTC, CD, HYP) ritim sınıfı değildir; bunlarla eğitilen model aritmi modeli sayılmaz.
- Eğitim katlarındaki insan onaysız kayıtların etkisini ölçün: AFIB kayıtlarının yaklaşık üçte biri, PACE kayıtlarının üçte ikisi, SVARR kayıtlarının dörtte üçü onaysız görünüyor. Kat 9 ve 10'da onaysız kayıt yoktur.
- PAC ve SVARR sınıflarını kullanacaksanız başarıyı cihaz bazında ayrı verin; model ritim yerine cihaz izini öğrenebilir.
- Hiç ritim etiketi olmayan kayıtları negatif saymadan önce ayırın; makale ilk sürümde 771 böyle kayıt bildirir \[P1\].
- En güncel sürümü kullanın ve sürüm numarasını yazın.
- Test katındaki AFIB, AFLT ve PACE hatalarını bir kardiyologla gözden geçirin; ritim etiketi hataları bildirilmiştir \[P22\].

> The raw waveform data was annotated by up to two cardiologists, who assigned potentially multiple ECG statements to each record.

> The in total 71 different ECG statements conform to the SCP-ECG standard and cover diagnostic, form, and rhythm statements.

> Patient ages above 89 years are stored as 300 for privacy reasons.

## Kaynakça

- **P1** Wagner P, Strodthoff N, Bousseljot RD et al. (2020). PTB-XL, a large publicly available electrocardiography dataset. *Scientific data*. <https://doi.org/10.1038/s41597-020-0495-6> (tam metni okundu)
- **P22** Peter Doggart, Alan Kennedy, Emily Foreman et al. (2022). Automated Identification of Label Errors in Large Electrocardiogram Datasets. *Computing in cardiology*. <https://doi.org/10.22489/cinc.2022.321>
- **P30** Taleban A, Sparapani R, Zlochiver S et al. (2026). Clinically-aligned explainable AI for atrial fibrillation detection: A U-Net inspired multi-lead ECG analysis framework. *Computer methods and programs in biomedicine*. <https://doi.org/10.1016/j.cmpb.2026.109474>
- **P37** Saim Zafar (2026). Interpretable ECG Arrhythmia Classification via 1D-CNN and Grad-CAM: Evaluating Lead-Wise Attention and Cross-Institutional Generalization on PTB-XL. *Zenodo (CERN European Organization for Nuclear Research)*. <https://doi.org/10.5281/zenodo.21845886>

## Kapsam ve sınırlar

Üst veri tablosu, etiket sözlüğü, iki değişiklik dosyası (baş kısımları) ve bir sinyal başlığı okundu. Dalga biçimleri açılıp incelenmedi; sinyal kalitesi tanıtım makalesine ve tablodaki notlara dayanır. Sinyal klasörlerinden yalnızca biri listelendi. Etiket sayıları tek tek ölçüldü, etiketlerin birlikte görülmesi ölçülmedi. \[P22\], \[P30\] ve \[P37\] yalnızca özet düzeyinde okunabildi; \[P22\] veri setinin eski sürümünü incelemiştir. Kaggle, anahtar olmadığı için aranmadı.

## Eksik taranan kaynaklar

Bu kaynaklarda gözden kaçan veri setleri olabilir:

- `kaggle`: Kaggle anahtarı yok (KAGGLE\_API\_TOKEN or KAGGLE\_USERNAME + KAGGLE\_KEY)
