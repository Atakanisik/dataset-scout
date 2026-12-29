# History of the dataset

**[BUS-BRA: A Breast Ultrasound Dataset for Assessing Computer-aided Diagnosis Systems](<https://zenodo.org/records/8231412>)**

`zenodo` · 2023-08-09 (this version published) · license: cc-by-4.0 · access: open · size: 127.7 MB

Found at the source on 2026-12-29.

BUS-BRA was released with a data paper to give breast ultrasound CAD research a larger annotated set with ready-made partitions \[P9\]. It quickly became a standard set for two tasks, lesion segmentation and benign/malignant classification, and later an external test set for models trained elsewhere. Patient-separated studies on it report AUCs of about 0.90 \[P3\], \[P28\], while a study that assigned images at random reports values up to 1.00 \[P20\]. Recent work has moved from new architectures to robustness: scanner shift, calibration and dependence on expert masks \[P32\], \[P15\], \[P28\]. In the searches made here, no study was found that has histological subtype prediction or the reliability of the single-reader annotations as its main question.

## Origin

The dataset was introduced by Gómez-Flores, Gregório Calas and Pereira \[P9\]. The images were acquired with four ultrasound scanners during systematic studies at the National Institute of Cancer in Rio de Janeiro, Brazil. The purpose was to supply images with lesion outlines, biopsy results and BI-RADS categories, together with standardized partitions for comparing CAD systems. A senior ultrasonographer made the BI-RADS assessment and outlined the lesions by hand. The acquisition years are not specified in the abstract or the record. Only the abstract of \[P9\] could be read.

## Versions

- 2023-03-14: 1.0
- 2023-08-09: 1.0

The Zenodo record lists two releases, both labelled 1.0. The source does not say what changed between them, and no changelog was found in the archive listing. The introducing paper describes 5- and 10-fold partitions \[P9\], and both are in the current archive. We checked them against the case identifiers: no patient appears in more than one fold in either file. Copies and conversions exist on Hugging Face; they were not compared with the original.

## Measured from the files

- Split by `kFold`: 1064 people, in more than one part: 0
- `Pathology` (rows/people): benign 1268/722, malignant 607/342

## Studies that used it (15)

### 2023 · BUS‐BRA: A breast ultrasound dataset for assessing computer‐aided diagnosis systems \[P9\]

Use: introduced it · read: abstract only · cited by 288

**Question asked:** Can a larger public breast ultrasound set with segmentation, biopsy and BI-RADS labels and fixed partitions support objective comparison of CAD systems?

**Findings:** Presents 1875 images from 1064 female patients, with 722 benign and 342 malignant cases, and 5- and 10-fold partitions. Deep networks for segmentation and classification were evaluated, but the abstract gives no performance figures.

> 5- and 10-fold cross-validation partitions are provided to standardize the training and test sets to evaluate and reproduce CAD systems

### 2024 · Role of inter- and extra-lesion tissue, transfer learning, and fine-tuning in the robust classification of breast lesions \[P20\]

Use: main data · read: full text · cited by 8

**Question asked:** Does tissue inside the lesion (erosion) or around it (dilation) improve benign/malignant classification?

**Findings:** Trained on 70% of the BUS-BRA images and tested on the other 30% and on BUSI; images were assigned at random. With dilated regions, VGG16 and EfficientNet-B7 reached AUCs of 0.954 and 0.994 on BUS-BRA and 1.00 on BUSI. Raw images performed worst.

> The images were randomly assigned to training and test sets.

### 2024 · A dual-branch and dual attention transformer and CNN hybrid network for ultrasound image segmentation \[P18\]

Use: one of several datasets · read: full text · cited by 11

**Question asked:** Does a hybrid of Transformer and CNN encoders segment ultrasound lesions better than either alone?

**Findings:** With 1,500 training and 375 test images, DDTransUNet reached a Dice of 88.23% against 87.00% for the plain U-Net. Pure Transformer models were weaker, for example Swin-Unet at 73.87. How the images were divided with respect to patients is not stated in the passages read.

> These are divided into 1,500 training samples and 375 test samples.

### 2025 · Lightweight U-Net for Breast Ultrasound Image Segmentation \[P13\]

Use: main data · read: abstract only · cited by 4

**Question asked:** Can a small U-Net with a MobileNetV2 encoder match larger segmentation models?

**Findings:** The model with 3.10 M parameters reached a Dice of 88.88% and a mean IoU of 81.26%, above the standard U-Net and Attention U-Net. The abstract does not state the split. Preprint.

> On the BUS-BRA dataset, the proposed model achieves a Dice coefficient of 88.88% and a mean IoU of 81.26%

### 2025 · BUSTR: Descriptor-Aware Vision-Language Learning for Breast Ultrasound Report Generation \[P68\]

Use: one of several datasets · read: abstract only · cited by 1

**Question asked:** Can ultrasound reports be generated when only structured labels and masks, not written reports, are available?

**Findings:** Reports were built from the annotations and mask-based radiomics. Report similarity and descriptor recovery improved over baselines; the gain in BI-RADS sensitivity and F1-score is reported for BrEaST, not for BUS-BRA.

> We evaluate BUSTR on the public BrEaST and BUS-BRA datasets using natural language generation and clinical efficacy metrics.

### 2026 · Breast Ultrasound AI Under Dataset Shift: A Patient-Leakage-Aware Benchmark \[P15\]

Use: one of several datasets · read: abstract only · cited by 10

**Question asked:** How much do classifiers lose when tested on another breast ultrasound dataset, with patient-level splitting?

**Findings:** Across BUSI, BUS-UCLM, BUS-BRA and BrEaST, mean AUROC fell from 0.801 in internal tests to 0.719 in cross-dataset tests. Region-of-interest input raised the vision transformer's mean external AUROC from 0.666 to 0.805. The abstract gives no figures for BUS-BRA alone.

> Cross-dataset testing was weaker on average than internal testing

### 2026 · An Interpretable Ensemble Transformer Framework for Breast Cancer Detection in Ultrasound Images \[P61\]

Use: external validation · read: abstract only · cited by 17

**Question asked:** Does a DeiT and ViT ensemble developed on BUSI generalize to other datasets and to BI-RADS classification?

**Findings:** Binary accuracy was 96.92% in the main experiment on BUSI and 86.77% on BUS-BRA, with an AUC of 85.90% on BUS-BRA. BI-RADS classification on BUS-BRA reached 76.68% accuracy.

> Performance decreased for fine-grained BI-RADS classification

### 2026 · Does Lesion Cropping Improve Breast Ultrasound Classification? A Case-Separated Evaluation of Expert and Automated Localization \[P3\]

Use: main data · read: abstract only · cited by 0

**Question asked:** Does cropping to the lesion, by an expert or automatically, improve classification over the full image?

**Findings:** With five case-separated folds, pooled ROC-AUC was 0.9071 for full images, 0.8885 for expert crops and 0.8666 for automatic crops, although the segmentation Dice was 0.8933. Expert cropping showed no clear improvement. Preprint.

> Automatic cropping reduced classification performance under the evaluated protocol despite substantial segmentation overlap and lesion retention.

### 2026 · A Mask-Conditioned Deep-Learning Framework with Quantitatively Evaluated Attention for Benign-Malignant Classification of Breast Ultrasound Images \[P28\]

Use: main data · read: abstract only · cited by 0

**Question asked:** How much does a classifier that receives the lesion mask as input depend on that mask?

**Findings:** With a patient-level 70/15/15 split, AUC was 0.903 with the expert mask, 0.849 with an automatic mask and 0.847 with the mask zeroed. The mask channel gave no AUC gain over region-only input on BUS-BRA, but did on BUSI.

> The design works well with expert masks and helps under distribution shift, but not with automatic masks

### 2026 · BoostCNN: Deep Learning AdaBoost-based Method for Easy and Difficult Nodule Classification in Ultrasound Images \[P30\]

Use: main data · read: abstract only · cited by 0

**Question asked:** Can a boosted CNN ensemble reduce false positives, alone or combined with the ultrasonographer's assessment?

**Findings:** Nine boosted models reached an accuracy of 88.38, sensitivity of 82.90 and specificity of 91.00. Combined with the ultrasonographer, accuracy was 88.21, sensitivity 84.21 and specificity 90.13. The abstract does not state the split.

> we also combined the ultrasonographer assessment and our BoostCNN prediction to evaluate joint performance

### 2026 · Device-specific conformal reliability under scanner-level acquisition shift in breast ultrasound CAD \[P32\]

Use: main data · read: abstract only · cited by 0

**Question asked:** Do conformal prediction guarantees hold when the scanner was not in the training data?

**Findings:** In leave-one-device-out tests with patient-disjoint splits, the malignant set-miss rate of EfficientNet-B0 was 0.004 for GE Logiq 7, 0.002 for GE Logiq 5 and 0.244 for Toshiba. Recalibration lowered the Toshiba rate to 0.057 but raised abstention to 0.603.

> These results document scanner-level differences in empirical conformal reliability

### 2026 · A Decoder-Free Soft-Token Segmenter for Point-of-Care Breast Ultrasound \[P41\]

Use: main data · read: abstract only · cited by 0

**Question asked:** Can lesions be segmented without a decoder, for point-of-care hardware?

**Findings:** The ViT-Tiny model reached an in-domain Dice of 0.869 at 1,257 images/s, against 0.909 at 74 images/s for the best model with a decoder. Most of the gap came from small lesions. Preprint.

> Most of the remaining gap came from small lesions

### 2026 · MSS-Trans-Net: Multitask semi-supervised learning with transformer-based network for breast cancer diagnosis in ultrasound scans \[P53\]

Use: one of several datasets · read: abstract only · cited by 0

**Question asked:** Does joint learning of reconstruction, segmentation and classification improve segmentation and transfer from BUSI?

**Findings:** On a patient-disjoint BUS-BRA test set, Dice reached 92.59% after full training on BUS-BRA. The abstract gives no figures for direct transfer from BUSI. Preprint.

> Cross-dataset behavior is examined on a patient-disjoint BUS-BRA test set under direct transfer, limited-target fine-tuning, and full target training.

### 2026 · Uncertainty-Guided Steering Vector Test-Time Adaptation for the Classification of Breast Ultrasound Images \[P2\]

Use: external validation · read: abstract only · cited by 0

**Question asked:** Can a classifier be adapted to a new hospital's images at test time without gradient updates?

**Findings:** BUS-BRA was one of 4 external datasets. The proposed method was competitive on BUS-BRA, but another method, SAR, had the highest AUROC there. The abstract gives no BUS-BRA value.

> SAR achieved the highest AUROC on BUS-BRA

### 2026 · Lesion-Centric Latent Phenotypes from Segmentation Encoders for Breast Ultrasound Interpretability \[P42\]

Use: external validation · read: abstract only · cited by 0

**Question asked:** Do segmentation encoders contain lesion phenotypes that are interpretable and related to malignancy?

**Findings:** Developed on BUSI and BUS-UCLM and tested on BUS-BRA; malignancy probing reached an AUC of 0.982. The abstract does not say clearly on which dataset this value was obtained. Preprint.

> On BUSI and BUS-UCLM with external testing on BUS-BRA, lesion-centric pooling and calibration improve separability

## What the literature adds up to

**Questions asked:** Four questions recur. First, can a new network segment the lesion better or with less computation \[P18\], \[P13\], \[P41\], \[P53\]? Second, can benign and malignant lesions be separated, and does it help to show the network the lesion region or mask \[P20\], \[P3\], \[P28\], \[P30\]? Third, does a model survive a change of dataset or scanner \[P15\], \[P61\], \[P2\], \[P32\], \[P42\]? Fourth, and less often, can the BI-RADS labels be predicted or turned into reports \[P61\], \[P68\]? Among the papers read, the third question belongs to the most recent years. Use as an external test set is common because the images come from a different country and different scanners than the other public sets; this reason is our inference.

**Agreements and conflicts:** Segmentation results are close to each other: Dice of 88.23% \[P18\], 88.88% \[P13\], 0.8933 \[P3\] and 0.909 \[P41\], with 92.59% as the highest \[P53\]. The splits differ, so the order of these models is not established. Classification with patient-separated data gives similar AUCs in two independent studies, 0.9071 \[P3\] and 0.903 \[P28\]. Studies agree that performance falls on data from another source \[P15\], \[P61\], and \[P32\] shows a comparable problem between scanners inside BUS-BRA. The main dispute is whether focusing on the lesion helps. \[P20\] reports that raw images were worst and lesion regions best; \[P3\] finds no benefit from expert crops and harm from automatic ones; \[P28\] finds that the mask channel adds nothing over region-only input on BUS-BRA. \[P15\] finds that region input helps mainly in external tests, and \[P28\] also sees a gain under distribution shift. A reading consistent with all but \[P20\] is that lesion focus helps across datasets but not within BUS-BRA; this is our inference.

**Problems in practice:** Splitting by image is the clearest problem. Most patients in the table have two images, and \[P20\] assigned images at random, so images of the same patient were probably on both sides; this is our inference, and it may explain part of the gap between its AUCs and those of \[P3\] and \[P28\]. The supplied folds avoid this, but several papers use their own split \[P18\], \[P20\], \[P28\], and some abstracts do not state one \[P13\], \[P30\]. Expert masks at test time also flatter results: AUC fell from 0.903 to 0.849 when an automatic mask replaced the expert one \[P28\]. Averages over scanners hide failures on a less represented one \[P32\]. Some headline values cannot be tied to BUS-BRA from the abstract, such as the 0.982 of \[P42\] and the 99.7% accuracy of \[P14\], which used several datasets. Finally, some studies score images and others average within patients \[P32\], \[P3\], so their figures are not directly comparable.

**Not found in the literature searched:**

- Can the histological subtype be predicted from the image? The table has a histology column, but in the papers found it appears only as a report descriptor \[P68\].
- How reliable are the lesion outlines and BI-RADS categories, which come from one ultrasonographer? No second reading of BUS-BRA was found.
- What characterizes the lesions where the BI-RADS category and the biopsy disagree, and do models fail on the same ones?
- How consistent are a model's predictions between the two images of the same patient?
- How much does the score of one fixed model change between a random image split and the supplied patient-separated folds?

**Citations by year (\[P9\], OpenAlex):** 2024: 17, 2025: 80, 2026: 191

## References

- **P9** Wilfrido Gómez‐Flores, Maria Júlia Gregório Calas, Wagner Coelho de Albuquerque Pereira (2023). BUS‐BRA: A breast ultrasound dataset for assessing computer‐aided diagnosis systems. *Medical Physics*. <https://doi.org/10.1002/mp.16812>
- **P20** Nastase IA, Moldovanu S, Biswas KC et al. (2024). Role of inter- and extra-lesion tissue, transfer learning, and fine-tuning in the robust classification of breast lesions. *Scientific reports*. <https://doi.org/10.1038/s41598-024-74316-5> (full text read)
- **P18** Zhang C, Wang L, Wei G et al. (2024). A dual-branch and dual attention transformer and CNN hybrid network for ultrasound image segmentation. *Frontiers in physiology*. <https://doi.org/10.3389/fphys.2024.1432987> (full text read)
- **P13** Wenyang Qiu, Ethan Hamburg, Yinkun Zhou et al. (2025). Lightweight U-Net for Breast Ultrasound Image Segmentation. *Research Square*. <https://doi.org/10.21203/rs.3.rs-6768159/v1>
- **P68** Rawa Mohammed, Mina Attin, Laxmi P. Gewali et al. (2025). BUSTR: Descriptor-Aware Vision-Language Learning for Breast Ultrasound Report Generation. *arXiv*. <https://doi.org/10.48550/arxiv.2511.20956>
- **P15** Lulu Wang (2026). Breast Ultrasound AI Under Dataset Shift: A Patient-Leakage-Aware Benchmark. *Diagnostics*. <https://doi.org/10.3390/diagnostics16101537>
- **P61** Riyadh M. Al-Tam, Aymen M. Al-Hejri, Fatma A. Hashim et al. (2026). An Interpretable Ensemble Transformer Framework for Breast Cancer Detection in Ultrasound Images. *Diagnostics*. <https://doi.org/10.3390/diagnostics16040622>
- **P3** EWLI KGD, WUIGA SA (2026). Does Lesion Cropping Improve Breast Ultrasound Classification? A Case-Separated Evaluation of Expert and Automated Localization. *Research Square*. <https://doi.org/10.21203/rs.3.rs-11868071/v1>
- **P28** Shawareb NIAA, Owda AY (2026). A Mask-Conditioned Deep-Learning Framework with Quantitatively Evaluated Attention for Benign-Malignant Classification of Breast Ultrasound Images. *Diseases (Basel, Switzerland)*. <https://doi.org/10.3390/diseases14120447>
- **P30** Motta PC, Silva BRS, Merino-Muñoz P et al. (2026). BoostCNN: Deep Learning AdaBoost-based Method for Easy and Difficult Nodule Classification in Ultrasound Images. *Ultrasound in medicine & biology*. <https://doi.org/10.1016/j.ultrasmedbio.2026.07.004>
- **P32** Kinalioglu IH (2026). Device-specific conformal reliability under scanner-level acquisition shift in breast ultrasound CAD. *Medical engineering & physics*. <https://doi.org/10.1088/1873-4030/aeb029>
- **P41** Raut C, Dhamija E, Sridar P (2026). A Decoder-Free Soft-Token Segmenter for Point-of-Care Breast Ultrasound. *Research Square*. <https://doi.org/10.21203/rs.3.rs-11559512/v1>
- **P53** Mehreen Kanwal, Yunsik Son (2026). MSS-Trans-Net: Multitask semi-supervised learning with transformer-based network for breast cancer diagnosis in ultrasound scans. *arXiv*. <https://doi.org/10.48550/arxiv.2612.33036>
- **P2** Cho WS, Park JH, Kim S et al. (2026). Uncertainty-Guided Steering Vector Test-Time Adaptation for the Classification of Breast Ultrasound Images. *Ultrasonic imaging*. <https://doi.org/10.1177/01617346261495108>
- **P42** Mittal P, Singh D, Rajput H et al. (2026). Lesion-Centric Latent Phenotypes from Segmentation Encoders for Breast Ultrasound Interpretability. *medRxiv*. <https://doi.org/10.64898/2026.03.06.26347800>
- **P14** Mohammad Abbadi, Yassine Himeur, Shadi Atalla et al. (2025). Interpretable Deep Transfer Learning for Breast Ultrasound Cancer Detection: A Multi-Dataset Study. *arXiv*. <https://doi.org/10.48550/arxiv.2509.05004>
- **P12** Hadeel Saad Alghamdi, Mufti Mahmud, Abdullah F. Al-Battal et al. (2026). Systematic Evaluation of Data Augmentation Strategies for Ordinal BI-RADS Classification in Breast Ultrasound: A Benchmark on BUS-BRA. *Communications in Computer and Information Science*. <https://doi.org/10.1007/978-3-032-42348-1_13>

## Scope and limits

Names searched: BUS-BRA and BUSBRA, sorted by citations, newest and oldest, plus papers citing \[P9\], also filtered by BI-RADS, bias and label noise, synthetic images, scanner shift, histology, despeckling and patient-level leakage. Only part of the citing papers was seen, so 'not asked' means not found in these searches. Full text was read in part for \[P18\] and \[P20\]; all other studies were read as abstracts only. The full texts of \[P15\] and \[P61\] could not be fetched after repeated attempts. \[P12\], a benchmark of BI-RADS classification on BUS-BRA, has no abstract available and is therefore not described.

## Sources not fully scanned

Datasets may have been missed in these sources:

- `kaggle`: no Kaggle key (KAGGLE\_API\_TOKEN or KAGGLE\_USERNAME + KAGGLE\_KEY)
