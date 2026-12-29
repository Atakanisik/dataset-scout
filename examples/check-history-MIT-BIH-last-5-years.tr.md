# Veri setinin tarihçesi

**[MIT-BIH Arrhythmia Database](<https://physionet.org/content/mitdb/1.0.0/>)**

`physionet` · 2005-02-24 (yayın) · lisans: Open Data Commons Attribution License v1.0 · erişim: Open · boyut: 104.3 MB

Kaynakta bulunduğu tarih: 2026-12-29.

Bu rapor son beş yılı (2021-12-29 sonrası) kapsar; köken ve sürümler bütünüyle anlatılmıştır. Veri seti aritmi algılayıcılarını ortak bir ölçütle değerlendirmek için kuruldu \[P9\] ve bu dönemde en çok kalp atımı sınıflandırmada kullanıldı. Dönemin başında öne çıkan soru yeni bir ağın kaç puan alacağıydı; dönemin sonunda, özellikle 2026'da, bu puanların görülmemiş hastada geçerli olup olmadığı da doğrudan sınandı \[P111\] \[P164\]. En sağlam bulgu şudur: aynı hastanın atımları hem eğitimde hem testte bulununca sonuçlar belirgin biçimde yükselir. Hasta ayrımlı bölmede supraventriküler ve füzyon atımları zor kalmaktadır; supraventriküler atımlarda ne kadar başarı sağlanabildiği ise tartışmalıdır.

## Köken

Kayıtlar Boston'daki Beth Israel Hospital'da toplandı. Bir bölümü rastgele seçildi, bir bölümü ise daha seyrek görülen ama klinik olarak önemli aritmileri temsil etsin diye seçildi. Amaç, aritmi algılayıcılarını değerlendirmek için ortak bir test malzemesi sağlamaktı. Veri setini tanıtan makale olarak George B. Moody ve Roger G. Mark'ın geriye dönük yazısı alınmıştır \[P9\]; bu yazı veri setinin ilk dağıtımından çok sonra yayımlanmıştır ve yalnızca özeti okunabildi.

## Sürümler

- 2005-02-24: 1.0.0

PhysioNet kaydında tek sürüm vardır; sürümler arasında ne değiştiğine ilişkin bir not bulunamadı. Dosya listesinde ayrı bir değişiklik günlüğü görülmedi. ANNOTATORS dosyası tek bir referans açıklama kümesi (atr) tanımlar: atım, ritim ve sinyal kalitesi. Başlık dosyalarına göre 202 numaralı kayıt, 201 ile aynı analog banttan alınmıştır; iki başlıkta yaş, cinsiyet ve ilaç satırları da aynıdır. Bu nedenle kayda göre yapılan bir bölme kendiliğinden kişiye göre bölme sayılmaz.

## Kullanan çalışmalar (15)

**Kapsanan dönem:** 2021-12-29 – 2026-12-29. Veri setini tanıtan çalışma dışında daha eski çalışmalar alınmadı.

### 2001 · The impact of the MIT-BIH Arrhythmia Database \[P9\]

Kullanım: veri setini tanıtan çalışma · okunan: yalnızca özet · atıf sayısı 6110

**Sorulan soru:** Veri seti nasıl kuruldu, ne içeriyor ve ortak bir test malzemesi alana ne kazandırdı?

**Bulgular:** Yazarlara göre bu, aritmi algılayıcılarını değerlendirmek için genel erişime açılan ilk standart test malzemesiydi ve 1980'den beri yaklaşık 500 merkezde kullanıldı. Üreticileri nesnel olarak ölçülebilir başarım üzerinden yarışmaya yönelttiğini belirtiyorlar. Yalnızca özet okunabildi.

> The MIT-BIH Arrhythmia Database was the first generally available set of standard test material for evaluation of arrhythmia detectors

### 2022 · Re-implementation of Convolutional Neural Network for Arrhythmia Detection \[P148\]

Kullanım: ana veri · okunan: yalnızca özet · atıf sayısı 31

**Sorulan soru:** Yayımlanmış bir CNN, standart bir yöntemle yeniden eğitilip değerlendirilince aynı başarıyı verir mi?

**Bulgular:** Sonuç hasta içi (intra-patient) düzende iyi, hastalar arası (inter-patient) düzende iyi değil. Hasta içi düzende bile duyarlılık ve kesinlik özgün makaleye göre düştü; yazarlar bunu özgün çalışmada test verisinin de çoğaltılmış olmasına bağlıyor. Özette sayı verilmiyor; tam metin okunamadı.

> This result indicates biased results caused by the oversampled test data in the original paper.

### 2022 · A Self-Contained STFT CNN for ECG Classification and Arrhythmia Detection at the Edge \[P77\]

Kullanım: ana veri · okunan: tam metin · atıf sayısı 186

**Sorulan soru:** Küçük bir CNN, uç cihazda (edge) ve görülmemiş hastalarda gerçek zamanlı atım sınıflandırabilir mi?

**Bulgular:** de Chazal'ın hastalar arası DS1/DS2 bölmesi kullanıldı. Üç sınıflı en iyi modelde test doğruluğu 98.18%, ortalama F1 92.17%. Sınıf sayısı artınca ortalama düştü: dört sınıflı modelde ortalama F1 68.18, beş sınıflıda 54.90. RR aralıkları modele girdi olarak verildi.

> In this work, the MIT-BIH dataset is partitioned according to the inter-patient division scheme proposed by Chazal et al.

### 2022 · Global ECG Classification by Self-Operational Neural Networks With Feature Injection \[P191\]

Kullanım: ana veri · okunan: yalnızca özet · atıf sayısı 107

**Sorulan soru:** Hastaya özel bilgi kullanmadan, dalga biçimi ile RR zamanlaması birleştirilerek hastalar arası sınıflandırma yapılabilir mi?

**Bulgular:** Hastalar arası düzende F1 normal atımda 99.15%, supraventriküler atımda 82.34%, ventriküler atımda 95.2%. Füzyon atımı için özette sonuç yok. Yalnızca özet okunabildi.

> We further inject temporal features based on RR interval for timing characterization.

### 2023 · A neuromorphic physiological signal processing system based on VO 2 memristor for next-generation human-machine interface \[P21\]

Kullanım: birkaç veri setinden biri · okunan: tam metin · atıf sayısı 86

**Sorulan soru:** VO2 memristör tabanlı nöromorfik bir donanım fizyolojik sinyalleri küçük bir ağla sınıflandırabilir mi?

**Bulgular:** Aritmi sınıflandırmada doğruluk 95.83%. Veri setinden seçilen 2000 atım rastgele 1664 eğitim ve 336 test örneğine bölündü; hasta ayrımı belirtilmiyor. Bu yüzden sonuç bir donanım gösterimi olarak okunmalı, hastalar arası başarım olarak değil (rapor yazarının çıkarımı).

> 2000 heartbeat samples were used as our dataset, which were randomly split into a training set of 1664 samples and a testing set of 336 samples.

### 2024 · Classification of imbalanced ECGs through segmentation models and augmented by conditional diffusion model \[P121\]

Kullanım: ana veri · okunan: tam metin · atıf sayısı 2

**Sorulan soru:** Koşullu difüzyon modeliyle üretilen yapay atımlar, az örnekli sınıfların tanınmasını iyileştirir mi?

**Bulgular:** Rastgele 80% eğitim, 10% doğrulama, 10% test bölmesinde ortalama F1 94.35%'ten 95.58%'e çıktı. Bölme hastaya göre değil; kazancın görülmemiş hastada sürüp sürmediği bu çalışmadan anlaşılmaz.

> The MIT-BIH dataset was randomly split into 80% train data, 10% validation data, and 10% test data.

### 2025 · A Lightweight, CPU-Deployable, and Interpretable ECG Arrhythmia Classification Pipeline Using the MIT-BIH Arrhythmia Database \[P13\]

Kullanım: ana veri · okunan: yalnızca özet · atıf sayısı 0

**Sorulan soru:** Derin ağ ve GPU olmadan, yorumlanabilir özniteliklerle atım sınıflandırılabilir mi?

**Bulgular:** Kayda göre bölmede en yüksek doğruluk rastgele ormanda 0.864, en yüksek ROC-AUC lojistik regresyonda 0.806. Ön baskıdır; yalnızca özet okunabildi.

> Using a record-wise split to reduce data leakage risk, RF achieved the highest accuracy (0.864), while LR provided the strongest one-vs-rest ROC-AUC (0.806).

### 2026 · HAT-ECG: Hybrid autoencoder-transformer architecture for ECG arrhythmia classification \[P8\]

Kullanım: birkaç veri setinden biri · okunan: tam metin · atıf sayısı 1

**Sorulan soru:** Otokodlayıcı-Transformer melezi, atıma göre ve hastaya göre bölmede ne kadar başarılı?

**Bulgular:** Atıma göre bölmede doğruluk 99.91% (5 sınıf) ve 99.69% (AAMI); hastaya göre bölmede 90.81%, F1 92.61%. Aynı model ve veri setinde yalnız bölme değişince başarım belirgin biçimde düştü. Makalenin tablosunda 201 eğitimde, 202 testtedir; başlık dosyaları bu iki kaydın aynı banttan geldiğini yazdığı için bölme tam olarak hasta ayrımlı değildir (rapor yazarının saptaması).

> Under this strict patient‐wise split, the proposed model achieved an overall classification accuracy of 90.81%, F1‐score 92.61%, Precision 94.11%, and Recall 91.72%

### 2026 · Rethinking Deep Ensembles for ECG Heartbeat Classification: A Reproducible Benchmark on MIT-BIH \[P111\]

Kullanım: ana veri · okunan: yalnızca özet · atıf sayısı 0

**Sorulan soru:** Derin topluluk (ensemble) modellerinin bildirilen üstünlüğü, tekrarlı deneyde ve görülmemiş hastada sürüyor mu?

**Bulgular:** Atıma göre bölmede en iyi topluluğun makro-F1 değeri 0.926, en iyi tek modelden yalnızca 0.002 yüksek. Hastalar arası bölmede makro-F1 0.30–0.43'e düştü; iki düzendeki model sıralamalarının korelasyonu 0.05. Yalnız atım biçimiyle supraventriküler ve füzyon atımları yakalanamadı (F1 en çok 0.11 ve 0.05). Ön baskıdır; yalnızca özet okunabildi.

> Gains on the beat-level split therefore need an inter-patient check before they count as progress.

### 2026 · Subject identity leaks into biosignal classifiers: a multi-dataset audit, a pre-training risk index and an open-source toolkit \[P164\]

Kullanım: birkaç veri setinden biri · okunan: yalnızca özet · atıf sayısı 2

**Sorulan soru:** Aynı kişinin hem eğitimde hem testte bulunması başarımı ne kadar şişiriyor?

**Bulgular:** Beş veri setinde makro-F1 şişmesi ≤0.01 (PTB-XL) ile 0.49 (MIT-BIH) arasında; en büyüğü bu veri setinde. Denetlenen 100 çalışmanın 12 %'si açıkça görülmüş kişilerde değerlendirme yapmış, 40 %'ı anlamaya yetecek bilgi vermemiş; bu oranlar beş veri setinin tümüne aittir. Hakem değerlendirmesinden geçmemiş ön baskıdır; yalnızca özet okunabildi.

> Inflation of macro-F1 ranged from ≤0.01 (PTB-XL) to 0.49 (MIT-BIH) and followed exposure and subject identifiability.

### 2026 · Lightweight adaptive split federated learning for patient-independent ECG arrhythmia classification \[P112\]

Kullanım: ana veri · okunan: yalnızca özet · atıf sayısı 0

**Sorulan soru:** Hasta verisi toplanmadan, bölünmüş federe öğrenmeyle hastadan bağımsız sınıflandırma yapılabilir mi?

**Bulgular:** Hastalar arası düzende doğruluk 93.97 ± 1.72%, ama makro-F1 60.07 ± 2.41%. Supraventriküler duyarlılık 64.8%, füzyon atımı neredeyse hiç yakalanmıyor. 1,781 supraventriküler test atımının 1,381'i tek bir kayıttan geliyor. İletilen ara değerlerden EKG geri çatılabildi. Yalnızca özet okunabildi.

> 1,381 of the 1,781 supraventricular test beats come from a single record

### 2026 · The Accuracy Paradox in Medical AI: Evidence from Subject-Independent ECG Arrhythmia Classification \[P53\]

Kullanım: ana veri · okunan: yalnızca özet · atıf sayısı 0

**Sorulan soru:** Her seferinde bir kişi dışarıda bırakıldığında klasik öğrenme modelleri ne kadar genelleniyor?

**Bulgular:** 43 kişiyle kişi dışarıda bırakmalı (LOSO) değerlendirmede rastgele ormanın doğruluğu 0.9212 ± 0.0072, makro-F1 değeri 0.4413 ± 0.0108. XGBoost'ta doğruluk daha düşük (0.8615 ± 0.0045), makro-F1 daha yüksek (0.4950 ± 0.0126). Füzyon atımında F1 sıfıra yakın. Ön baskıdır; yalnızca özet okunabildi.

> overall accuracy alone may not adequately represent model performance in highly imbalanced, subject-independent ECG classification

### 2026 · GCTRNet: global context-gated temporal refinement for short-window ECG-based premature ventricular contraction detection \[P104\]

Kullanım: ana veri · okunan: tam metin · atıf sayısı 0

**Sorulan soru:** İki saniyelik pencerelerde ventriküler erken atım (PVC) hastadan bağımsız saptanabilir mi ve model başka bir veri setine taşınır mı?

**Bulgular:** Kayda göre sabit bölmede GCTRNet'in tek tohumdaki doğruluğu 99.65%, duyarlılığı 96.82%. Dondurulmuş model CPSC2021 alt kümesinde 84.75% duyarlılık verdi, ama kesinlik 48.72%'ye indi. İçeride en iyi olan ResNet1D dışarıda 5.98% kesinlikte kaldı: içerideki sıralama dışarıda korunmadı.

> the difference in model rankings between internal and external evaluation indicates that achieving good performance on MITDB does not guarantee the successful transfer of models to CPSC2021

### 2026 · Trustworthy AI for Synthetic ECG Classification: A Digital‐Twin‐Style Framework With External Validation \[P80\]

Kullanım: dış doğrulama · okunan: yalnızca özet · atıf sayısı 0

**Sorulan soru:** Yalnız yapay EKG ile eğitilen sınıflandırıcılar gerçek kayıtlarda çalışır mı?

**Bulgular:** Yapay veride 1D-CNN doğruluğu 0.9978. Uyarlama yapılmadan 573 MIT-BIH parçasında doğruluk 0.1449. Kayıt ayrımlı ince ayar makro-F1'i 0.0533'ten 0.3006'ya çıkardı, ama iç başarımın çok altında kaldı. Yalnızca özet okunabildi.

> Zero‐shot transfer to 573 mapped MIT‐BIH segments was poor (accuracy 0.1449

### 2026 · A real-time infrastructure transforming HRV streams into inference-ready, context-aware data objects for digital biomarker development \[P32\]

Kullanım: dış doğrulama · okunan: tam metin · atıf sayısı 0

**Sorulan soru:** Gömülü bir EKG-RR zinciri, uzman açıklamalarına göre atımları ne kadar doğru buluyor?

**Bulgular:** 48 kaydın tümünde, 109,494 referans atımda F1 0.9851; bağımsız Hamilton algılayıcısında 0.9844. Parametreler bu veri setinde ayarlanmadı. Eşleşen atımlarda medyan mutlak zamanlama hatası 86.0 ms, Hamilton'da 61.6 ms.

> No detector parameters were optimized on MIT-BIH.

## Literatürün toplamı ne söylüyor

**Sorulan sorular:** Okunan çalışmalarda beş soru öne çıkıyor. (1) Hangi mimari atımları daha iyi sınıflandırır? \[P8\] \[P77\] \[P191\] En sık sorulan soru budur; 368 çalışmalık bir derlemede çalışmaların 61%'i bu veri setini kullanıyor \[P71\]. (2) Az örnekli sınıflar yapay veriyle veya yeniden örneklemeyle kurtarılabilir mi? \[P121\] \[P165\] (3) Model küçük ya da yeni bir donanıma sığar mı? \[P77\] \[P21\] (4) Hasta verisi paylaşılmadan öğrenilebilir mi? \[P112\] \[P55\] (5) Bildirilen başarı görülmemiş hastada ve başka veri setinde sürer mi? \[P148\] \[P53\] \[P111\] \[P164\] \[P104\] Bunların dışında veri seti QRS algılayıcılarını sınamak için de kullanılıyor \[P32\]. Dönem içindeki belirgin değişim, okunan makalelere dayanan bir çıkarımla, beşinci sorunun bir yan not olmaktan çıkıp başlı başına çalışma konusu olmasıdır.

**Uyuşan ve çelişen bulgular:** Uzlaşılan noktalar: Bölme hastaya göre yapılınca başarım düşer; bunu aynı modelle iki düzeni karşılaştıran çalışmalar \[P8\] \[P111\] \[P148\], beş veri setli denetim \[P164\] ve derleme \[P71\] ayrı ayrı bildiriyor. Doğruluk yüksekken makro-F1 düşük olabilir \[P53\] \[P112\]. Füzyon atımı hastalar arası düzende neredeyse yakalanamıyor \[P53\] \[P111\] \[P112\]. QRS saptama ise atım sınıflandırmaya göre çok daha oturmuş görünüyor; iki bağımsız algılayıcı neredeyse aynı F1'i veriyor \[P32\]. Çelişen noktalar: Supraventriküler atımda sonuçlar uzlaşmıyor. Hastalar arası düzende \[P191\] F1 82.34%, \[P77\] en iyi modelinde 82.14 bildirirken, \[P111\] en çok 0.11 buluyor. Olası neden girdidir: ilk ikisi RR aralığını kullanıyor, sonuncusu yalnız atım biçimini. Bu bir çıkarımdır; üç çalışma aynı koşullarda karşılaştırılmadı. İkinci çelişki sınıf dengelemede: rastgele bölmede yapay veri F1'i artırıyor \[P121\], DS1/DS2 bölmesinde ise yapay olmayan bir dengeleme yöntemi dengelenmemiş temel modeli geçemiyor \[P165\]. Yöntemler farklı olduğu için bu, difüzyonla çoğaltmanın işe yaramadığını göstermez. Bölmeleri, sınıf sayıları ve ortalama alma biçimleri farklı olduğundan bu makalelerin puanları tek bir sıralamaya konamaz.

**Uygulamadaki sorunlar:** (1) Atıma göre rastgele bölme: aynı hastanın atımları iki tarafa düşer. Bu veri setinde makro-F1'i 0.49'a kadar şişirebildiği bildirildi \[P164\]. Derlemede çalışmaların 86.7%'si hasta içi, 10.3%'ü hastalar arası düzen bildiriyor \[P71\]. (2) Test verisini de çoğaltmak: yeniden uygulama çalışması özgün sonuçların bu yüzden yanlı olduğunu söylüyor \[P148\]. (3) Yalnız doğruluk vermek: normal atımlar baskın olduğu için azınlık sınıflarındaki başarısızlık gizlenir \[P53\]. (4) Zor sınıfları çıkarmak: \[P77\] içinde üç sınıflı modelin ortalama F1'i 92.17, beş sınıflınınki 54.90. (5) Tek kayda bağlı sonuç: supraventriküler test atımlarının çoğu tek kayıttan geliyor \[P112\]; bu sınıftaki puan büyük ölçüde bir kişiyi ölçüyor olabilir (çıkarım). (6) Hasta ayrımlı denen bölmede ortak kişi: DS1/DS2 tablosunda 201 eğitimde, 202 testtedir \[P77\]; \[P8\] de böyle böler. Başlık dosyalarına göre iki kayıt aynı banttan gelir. Bir çalışma bir katılımcının iki tarafta da bulunduğunu açıkça yazıyor \[P169\]. (7) Tek veri setinde kalmak: içerideki model sıralaması dış veride değişebiliyor \[P104\].

**Taranan literatürde bulunamayanlar:**

- 201 ve 202 kayıtlarının aynı kişiden gelmesi, DS1/DS2 bölmesiyle bildirilen puanları ne kadar etkiliyor? Ortak katılımcıyı belirten bir çalışma var \[P169\], ama etkinin büyüklüğünü ayrıca ölçen bir çalışma aramalarda çıkmadı. Kişi sızıntısını genel olarak ölçen denetimin \[P164\] yalnız özeti okunabildi; tam metninde bu soruya değinilmiş olabilir.
- Atım sınıflandırıcılarının hatası cinsiyete ve yaşa göre değişiyor mu? Tüm yıllarda yapılan aramalarda bu veri setinde alt grup başarımı veren bir çalışma çıkmadı. Kişi sayısı az olduğundan sonuç ancak keşif niteliğinde olabilir (çıkarım).
- Başlık dosyalarında yazan ilaçlar (örneğin 201 ve 202'de digoksin) atım biçimini ve sınıflandırıcı hatasını etkiliyor mu? Tüm yıllarda yapılan ilaç aramalarında bunu soran bir çalışma çıkmadı.

**Yıllara göre atıf (\[P9\], OpenAlex):** 2012: 58, 2013: 95, 2014: 111, 2015: 147, 2016: 152, 2017: 213, 2018: 288, 2019: 298, 2020: 410, 2021: 501, 2022: 563, 2023: 593, 2024: 641, 2025: 784, 2026: 1133

## Kaynakça

- **P9** George B Moody, Roger G. Mark (2001). The impact of the MIT-BIH Arrhythmia Database. *IEEE Engineering in Medicine and Biology Magazine*. <https://doi.org/10.1109/51.932724>
- **P148** Muhammad Ilham Rizqyawan, Yahdi Siradj, M. Faizal Amri et al. (2022). Re-implementation of Convolutional Neural Network for Arrhythmia Detection. *International Journal on Advanced Science, Engineering and Information Technology*. <https://doi.org/10.18517/ijaseit.12.4.13435>
- **P77** Mohammed M. Farag (2022). A Self-Contained STFT CNN for ECG Classification and Arrhythmia Detection at the Edge. *Sensors*. <https://doi.org/10.3390/s23031365> (tam metni okundu)
- **P191** Muhammad Uzair Zahid, Serkan Kiranyaz, Moncef Gabbouj (2022). Global ECG Classification by Self-Operational Neural Networks With Feature Injection. *IEEE Transactions on Biomedical Engineering*. <https://doi.org/10.1109/tbme.2022.3187874>
- **P21** Yuan R, Tiw PJ, Cai L et al. (2023). A neuromorphic physiological signal processing system based on VO 2 memristor for next-generation human-machine interface. *Nature communications*. <https://doi.org/10.1038/s41467-023-39430-4> (tam metni okundu)
- **P121** Kwak J, Jung J (2024). Classification of imbalanced ECGs through segmentation models and augmented by conditional diffusion model. *PeerJ. Computer science*. <https://doi.org/10.7717/peerj-cs.2299> (tam metni okundu)
- **P13** Weihao Cheng (2025). A Lightweight, CPU-Deployable, and Interpretable ECG Arrhythmia Classification Pipeline Using the MIT-BIH Arrhythmia Database. *Research Square*. <https://doi.org/10.21203/rs.3.rs-8415145/v1>
- **P8** Sharbaf Movassaghpour S, Kargar M, Bayani A (2026). HAT-ECG: Hybrid autoencoder-transformer architecture for ECG arrhythmia classification. *Physiological reports*. <https://doi.org/10.14814/phy2.70990> (tam metni okundu)
- **P111** Swapneswar Mishra, Samrat Aditya Keshari Parida (2026). Rethinking Deep Ensembles for ECG Heartbeat Classification: A Reproducible Benchmark on MIT-BIH. *Zenodo (CERN European Organization for Nuclear Research)*. <https://doi.org/10.5281/zenodo.25321458>
- **P164** Selçuk Özçelik (2026). Subject identity leaks into biosignal classifiers: a multi-dataset audit, a pre-training risk index and an open-source toolkit. *Zenodo (CERN European Organization for Nuclear Research)*. <https://doi.org/10.5281/zenodo.22980900>
- **P112** J Venkatesh, Viswanathan A (2026). Lightweight adaptive split federated learning for patient-independent ECG arrhythmia classification. *Scientific Reports*. <https://doi.org/10.1038/s41598-026-77757-2>
- **P53** Sahed HM, Zaman M, Ozaydin F (2026). The Accuracy Paradox in Medical AI: Evidence from Subject-Independent ECG Arrhythmia Classification. *Preprints.org*. <https://doi.org/10.20944/preprints202611.2459.v1>
- **P104** Shi M, Yang Y, Chen J (2026). GCTRNet: global context-gated temporal refinement for short-window ECG-based premature ventricular contraction detection. *Frontiers in physiology*. <https://doi.org/10.3389/fphys.2026.1979923> (tam metni okundu)
- **P80** Umut Saray, Yalçın Kaplan (2026). Trustworthy AI for Synthetic ECG Classification: A Digital‐Twin‐Style Framework With External Validation. *Digital Twins and Applications*. <https://doi.org/10.1049/dgt2.70060>
- **P32** Gellisch M, Marcus K, Zahn P et al. (2026). A real-time infrastructure transforming HRV streams into inference-ready, context-aware data objects for digital biomarker development. *NPJ digital medicine*. <https://doi.org/10.1038/s41746-026-03610-5> (tam metni okundu)
- **P71** Qiao Xiao, Khuan Lee, Siti Aisah Mokhtar et al. (2023). Deep Learning-Based ECG Arrhythmia Classification: A Systematic Review. *Applied Sciences*. <https://doi.org/10.3390/app13084964>
- **P165** Umar Zaky, Edi Noersasongko, Purwanto et al. (2026). Adaptive stride and energy pooling hybrid windowing for non-synthetic class balancing of electrocardiogram signals: intra-patient versus patient-independent evaluation. *Array*. <https://doi.org/10.1016/j.array.2026.101579>
- **P55** Shah D (2026). Privacy-Preserving Federated Learning for Wearable Arrhythmia Detection: A Comprehensive Trade-off Analysis. *Research Square*. <https://doi.org/10.21203/rs.3.rs-11238805/v1>
- **P169** I. Piriev (2026). Engineering assessment of secure ECG telemetry with edge analytics and cloud verification. *Международный научный журнал «Инженер»*. <https://doi.org/10.56143/3030-3893-2026-4-121-129>

## Kapsam ve sınırlar

Aramalarda "MIT-BIH Arrhythmia" ve "mitdb" adları kullanıldı; en çok atıf alan, en yeni ve en eski kullanıcılara, ayrıca \[P9\]'a atıf yapan makalelere konu konu bakıldı (QRS saptama, gürültü giderme, hastalar arası sınıflandırma, sızıntı). Veri seti çok yaygın kullanıldığı için buradaki çalışmalar bir seçkidir, sistematik derleme değildir. Tam metni okunanlar: \[P8\], \[P21\], \[P32\], \[P77\], \[P104\], \[P121\]. Diğerlerinin yalnızca özeti okunabildi: \[P9\], \[P13\], \[P53\], \[P80\], \[P111\], \[P112\], \[P148\], \[P164\], \[P191\]; bağlam için anılan \[P55\], \[P71\], \[P165\] ve \[P169\] için de durum aynıdır. \[P13\], \[P53\], \[P111\] ve \[P164\] ön baskıdır. Sorulmamış sorular için tüm yıllarda "sex age bias fairness", "male female gender differences", "demographic subgroup performance", "medication digoxin effect" ve "records 201 and 202" gibi sorgular denendi. Bir sorunun bulunamaması, hiç sorulmadığını kanıtlamaz. Kaggle, anahtar olmadığı için aranamadı.

## Eksik taranan kaynaklar

Bu kaynaklarda gözden kaçan veri setleri olabilir:

- `kaggle`: Kaggle anahtarı yok (KAGGLE\_API\_TOKEN or KAGGLE\_USERNAME + KAGGLE\_KEY)
