# Research ideas for the dataset

**[A dataset of EEG recordings from: Alzheimer's disease, Frontotemporal dementia and Healthy subjects](<https://openneuro.org/datasets/ds004504>)**

`openneuro` · 2023-02-17 (published) · license: CC0 · access: Open · size: 2.6 GB

Found at the source on 2026-12-29.

Classifying this cohort with yet another network is saturated, and a review of 46 such studies shows that much of the reported gain comes from weak validation \[P18\]. The strongest idea therefore tests a mechanism: whether the reported 10 Hz photic-driving deficit in dementia \[P168\] is a loss of visual responsiveness or only the consequence of a slowed alpha rhythm that 10 Hz no longer matches. It uses each person's resting alpha frequency from this dataset and the flash-by-flash markers of the companion recording of the same people, needs no large model, and gives an interpretable answer whichever way it turns out. The full text of \[P168\] could not be opened and must be obtained before starting.

## What has been done

Most work on these recordings is diagnostic classification. A scoping review of 46 machine-learning studies found mean accuracy for AD versus controls falling from 90.81% overall to 82.11% in the most rigorous studies, and traditional algorithms performing comparably to deep ones under proper validation \[P18\]. One study measured the gain of EEG over demographics on this cohort and found that a multi-cohort AD model also flagged FTD \[P14\]. Group-level findings conflict: one paper reports increased alpha power in AD and FTD \[P2\], another reports lower relative alpha in both \[P7\]. A multiverse of 1,280 pipelines on this cohort showed that the theta/alpha ratio depends strongly on the analysis choices \[P128\]. The companion photic-stimulation recording \[P182\] has been used to add task features to classifiers \[P181\], and a preprint title reports a 10 Hz driving deficit shared by AD and FTD \[P168\]. Many of these papers could be read only as abstracts.

## Open gaps

- **It is not established whether a weaker 10 Hz photic response in dementia is separate from the slowing of the resting alpha rhythm.** A deficit at 10 Hz shared by AD and FTD is reported in the title of \[P168\]; in adults without a stated diagnosis the flicker response was highest when the flicker matched the individual alpha frequency \[P222\]. I found no paper in the searches that joins the two in dementia.
- **Vigilance during the eyes-closed recording is not controlled in the AD versus FTD comparisons I read, although drowsiness and disease both slow the EEG.** Excessive daytime somnolence was more frequent in FTD than in AD \[P149\]; patients with MCI due to AD show different delta and alpha activity on the way to light sleep \[P97\]; vigilance changes resting-state microstate parameters and the authors ask for it to be considered \[P38\].
- **It is not known how much of the diagnostic signal in this cohort comes from eyes, muscles and other non-brain sources.** In large EEG collections peripheral signals alone predicted age and sex \[P90\]. Work on this cohort compared raw and preprocessed versions for connectivity measures \[P44\] but, in the abstract, did not isolate the removed part.
- **Autonomic information in EEG recorded without an ECG channel is unused in dementia cohorts.** A review argues that EEG and heart-rate variability together are more informative than either alone \[P186\], and a cardiogenic-artefact detector was proposed as a route to heart-rate features without ECG \[P209\]. I found no application of this to dementia EEG.

## Ideas (4)

### 1. Lost response or detuned rhythm? Explaining the 10 Hz photic-driving deficit in AD and FTD by the individual resting alpha frequency

**Novelty:** moderate · **Feasibility:** high · **Data:** [A dataset of EEG recordings from: Alzheimer's disease, Frontotemporal dementia and Healthy subjects](<https://openneuro.org/datasets/ds004504>), [A complementary dataset of open-eyes EEG recordings in a photo-stimulation setting from: Alzheimer's disease, Frontotemporal dementia and Healthy subjects](<https://openneuro.org/datasets/ds006036>)

**Core idea:** Each participant's resting alpha frequency is measured in the eyes-closed recording and the phase-locked response to 5, 10, 15 and 20 Hz flashes in the companion recording of the same person. The response at 10 Hz is then modelled as a function of the distance between 10 Hz and that person's own alpha frequency. The new part is a test that separates two explanations of the same deficit: a visual system that responds less, and a visual system driven away from its resonance.

**Why it should work:** A driven oscillator responds most strongly near its natural frequency. In a study of 34 participants the flicker response was indeed highest at the individual alpha frequency compared with 2 Hz above or below \[P222\]. If dementia lowers the alpha frequency, a fixed 10 Hz flash is further from resonance for patients than for controls, so their response would drop even with an intact visual pathway (inference). The two explanations predict different profiles over the stimulation frequencies: detuning weakens 10 Hz selectively and spares 5 Hz, while a general loss weakens all frequencies.

**Hypothesis:** At least half of the group difference in 10 Hz phase locking between patients and controls disappears once the distance between 10 Hz and the individual alpha frequency is in the model, and the 5 Hz response does not show a deficit of the same size.

**Signal and image processing:** Resting recording: raw files, band-pass 0.5-45 Hz, average reference with a linked-mastoid sensitivity analysis only if the reference can be confirmed, 4 s Welch windows, aperiodic fit over 2-40 Hz. Alpha frequency is the peak or centre of gravity of the periodic part at O1, O2, P3, Pz, P4 within 5-13 Hz, so that slowed peaks are not lost; participants without a peak are reported as a separate group, not dropped silently. Photic recording: cut each stimulation train by the 'PHOTO' labels, use the 'Photo/HV mark' events as flash onsets, check the true rate from their intervals, and compute phase locking to the flashes and signal-to-noise ratio (target bin against neighbouring bins) at the stimulation frequency and its harmonics. No ASR on the photic data, because it may remove large driven responses.

**Model:** Main model: linear regression of the 10 Hz response on group, distance to the individual alpha frequency, age and sex, followed by a mediation analysis with bootstrap over persons. Second model: mixed model over all stimulation frequencies with person as random effect, with the response described by a resonance curve centred on the individual alpha frequency. Baseline: the same model centred on a fixed 10 Hz for everyone. Ablations: resting alpha power instead of frequency; alpha frequency shuffled between persons within group. No deep network is needed for 88 people.

**Evaluation:** The person is the unit. Primary metric: proportion of the group effect explained by detuning, with a 95% bootstrap interval. Secondary: difference in leave-one-person-out prediction error between the person-centred and the fixed resonance curve, tested by permutation. AD and FTD are analysed separately and together. There is no external validation: I found no second open dementia dataset with photic stimulation in the searches made.

**Difference from the closest work:** \[P168\] reports the 10 Hz deficit in its title and \[P181\] uses photic features to classify; neither abstract or title mentions testing distance to the individual alpha frequency as the cause. \[P222\] shows the resonance effect but not in dementia. The full text of \[P168\] was not available, so an overlap there cannot be excluded.

**Risks:** The three event files I opened hold one labelled train per frequency, and one of them has no 5 Hz label, so the response estimate rests on little data and some frequencies will be missing. Eyes may have been closed during part of the trains; the event files mark eye opening and closing and this must be a covariate. Many patients may have no clear alpha peak. Alpha frequency may be a consequence of the same damage, so mediation is not proof of cause. The hypothesis is refuted if the group effect stays the same after including the distance, or if 5, 15 and 20 Hz are reduced as much as 10 Hz.

**First step:** Obtain the full text of \[P168\]. Then, in three days, read all event files of the companion dataset and count who has a usable train at each frequency, estimate the alpha frequency for all 88 people, and plot the 10 Hz response against the distance for controls only. Stop if fewer than about 60 people have a usable 10 Hz train or if fewer than two thirds have a measurable alpha peak.

**Novelty check:** searches: “photic driving steady-state response individual alpha frequency Alzheimer frontotemporal dementia”; “flicker entrainment detuning individual alpha frequency resonance steady-state visual evoked”; “intermittent photic stimulation 10 Hz response Alzheimer's disease alpha peak slowing”. Closest work: \[P168\], \[P222\], \[P181\]

### 2. Is it dementia or drowsiness? Vigilance-matched comparison of AD and FTD in the eyes-closed recording

**Novelty:** moderate · **Feasibility:** medium · **Data:** [A dataset of EEG recordings from: Alzheimer's disease, Frontotemporal dementia and Healthy subjects](<https://openneuro.org/datasets/ds004504>), [Resting-state EEG and ARSQ](<https://data.mendeley.com/datasets/wnp3jnymvn>)

**Core idea:** The minutes of each recording are ordered by how alert the person is relative to their own baseline, and the groups are compared only at matched vigilance. This turns an uncontrolled nuisance into two measurable quantities: the slowing that remains when alert, and the speed at which alertness is lost. The question is which of the two separates FTD from AD.

**Why it should work:** Falling asleep replaces alpha by theta, which is also the pattern described for dementia. Averaging many minutes of eyes-closed EEG therefore mixes a stable trait with a changing state. Daytime somnolence is reported more often in FTD than in AD \[P149\], so the mixture may differ between exactly the two groups that are hardest to separate. Differences in which minutes are analysed could also contribute to conflicting alpha results such as \[P2\] and \[P7\] (inference).

**Hypothesis:** Vigilance declines faster in FTD than in AD during the recording, and matching vigilance changes the AD versus FTD difference in theta/alpha ratio by more than its bootstrap standard error.

**Signal and image processing:** Raw files, 0.5-45 Hz, own artefact handling that keeps the time axis: bad segments are marked, not cut out, because the supplied preprocessed version has removed bad periods. Epochs of 4 s. Per epoch: posterior alpha relative to the person's own first two minutes, frontal-to-posterior alpha ratio, theta with the aperiodic part removed, slow rolling eye movements from F7-F8 at 0.2-0.6 Hz (close to the amplifier's lower limit given by the 0.3 s time constant, so to be checked first), and detected wake slow waves. Fixed thresholds from healthy people must not be used, because slowed alpha would be scored as drowsiness.

**Model:** A three-state hidden Markov model with person-specific emission means and shared transitions, fitted without diagnosis labels; few parameters suit 88 people. A mixed model then compares groups with state, minute, age, sex and MMSE as covariates. Baseline: the usual average over the whole recording, and simple use of the first three minutes only. Ablations: remove the eye-movement channel; replace the state by the minute alone.

**Evaluation:** Validity of the vigilance index: rank correlation with the Stanford and visual analogue sleepiness ratings in the second dataset, with a 95% interval. Primary result in the main dataset: change in the standardised AD-FTD difference after matching, with a bootstrap over persons. Secondary: AUC of AD versus FTD from vigilance dynamics alone, in repeated person-level nested cross-validation, against age, sex and MMSE. Two epochs of one person never fall on both sides.

**Difference from the closest work:** \[P97\] staged vigilance in MCI due to AD against healthy elderly but not in FTD; \[P149\] used reports of sleep symptoms, not EEG; \[P237\] studied wake slow waves in people with subjective decline. I found no direct match for vigilance-matched AD versus FTD comparison in these searches.

**Risks:** There is no sleepiness rating or sleep scoring in the main dataset, and the validation dataset has healthy volunteers aged 18-35, so the index is not validated in patients. Technicians may have alerted participants; this is not specified. Medication is not specified. The hypothesis is refuted if the decline does not differ between groups and matching leaves the group difference unchanged; that would itself support the usual averaging.

**First step:** In four days compute posterior alpha, theta and the F7-F8 slow eye signal per minute for all 88 people and plot each group over time. Have a person trained in EEG look blindly at 10 recordings. Stop if there is no trend over time in any group or if the index does not follow the visual impression.

**Novelty check:** searches: “drowsiness vigilance confound resting EEG Alzheimer's disease classification”; “EEG vigilance dynamics VIGALL dementia frontotemporal Alzheimer”; “sleepiness during resting-state EEG recording Alzheimer patients alpha slowing theta drowsy epochs”; “vigilance fluctuations resting EEG frontotemporal dementia”. Closest work: \[P97\], \[P149\], \[P237\]

### 3. What the cleaning threw away: how much diagnosis can be read from the non-brain part of the EEG

**Novelty:** moderate · **Feasibility:** high · **Data:** [A dataset of EEG recordings from: Alzheimer's disease, Frontotemporal dementia and Healthy subjects](<https://openneuro.org/datasets/ds004504>)

**Core idea:** The recording is separated into a brain part and a peripheral part (eyes, muscles, and the time and amount of rejected data), and each is given to the same classifiers. The result is a measured share of diagnostic performance that does not need the brain. The same test is applied to the cleaned signal, to see whether cleaning removes this information or leaves its trace.

**Why it should work:** Patients may move the eyes, tense the jaw or shift more than controls (inference). Such signals enter all scalp channels and overlap with delta at frontal and beta at temporal sites, which are regions where AD and FTD are expected to differ. ASR and component rejection also remove different amounts from each person and lower the rank of the data, which can itself be informative for covariance-based or connectivity models.

**Hypothesis:** The peripheral part alone separates patients from controls with a person-level AUC whose 95% interval lies above 0.5, and adding it to the brain part does not raise the AUC once age and sex are included.

**Signal and image processing:** Start from raw files, 0.5-100 Hz with a 50 Hz notch, checking the usable bandwidth first because the README gives a 70 Hz amplifier filter and the sidecar of the participant I opened gives a 0.4-50 filter. Extended Infomax ICA on 19 channels, ICLabel probabilities, then two reconstructions: brain components only, and eye plus muscle components only. Separate table per person: share of time flagged by ASR at cut-off 17, number of rejected components, recording length, rank. The supplied preprocessed files are used as a third version.

**Model:** Two simple models fitted identically to every version: regularised logistic regression on log band power, and a Riemannian tangent-space classifier with rank reduction. One small convolutional network (EEGNet size) is added to see whether end-to-end models use the peripheral part more. Baselines: age and sex only; cleaning statistics only. Ablations: eyes only, muscles only, and equal rank for all versions so that rank cannot act as a cue.

**Evaluation:** Repeated 5-fold cross-validation grouped by person, with ICA fitted per person without labels and all selection inside the training folds. Primary metric: person-level AUC with bootstrap interval for AD-CN, FTD-CN and AD-FTD. Comparison of versions by paired bootstrap over the same persons, and a label-permutation control for the entire pipeline.

**Difference from the closest work:** \[P90\] measured brain against peripheral information for age and sex in general EEG collections; here the target is dementia diagnosis, where the peripheral part may itself be a symptom. \[P128\] varied ICA and artefact correction for the theta/alpha ratio but did not, in its abstract, test the removed part. \[P44\] compared raw and supplied preprocessed files for connectivity measures.

**Risks:** With 19 channels ICA does not separate sources cleanly, so the peripheral part will contain some brain signal and its AUC is an upper limit. This must be shown with a semi-synthetic test: add known eye and muscle signals to clean segments and measure the leakage. There are no EOG or EMG channels to check against. The hypothesis is refuted if the peripheral part performs at chance.

**First step:** In three days compute only the cleaning statistics (flagged time, rejected components, recording length) for 88 people and test whether they alone separate the groups. In parallel run ICLabel on 10 people and inspect the leakage of alpha into the eye and muscle components. Stop the separation part if posterior alpha is clearly present there in most people.

**Novelty check:** searches: “artifact removal preprocessing influences EEG dementia classification eye movement muscle artifacts informative”; “peripheral signals ocular muscle ICA components predict dementia Alzheimer EEG machine learning”; “artifact subspace reconstruction ICA effect on Alzheimer EEG classification raw versus preprocessed shortcut learning”. Closest work: \[P90\], \[P128\], \[P44\]

### 4. A heart signal hidden in the EEG: recovering heartbeat intervals without ECG to compare autonomic function in AD and FTD

**Novelty:** high · **Feasibility:** low · **Data:** [A dataset of EEG recordings from: Alzheimer's disease, Frontotemporal dementia and Healthy subjects](<https://openneuro.org/datasets/ds004504>), [N&C-TEC: ECG and EEG files](<https://data.mendeley.com/datasets/7r4z3p3g4m>)

**Core idea:** The heart's electric field reaches the mastoid and temporal electrodes and is normally removed as an artefact. Here it is recovered as a source of beat times, and heart-rate variability is derived from it for a cohort that has no ECG channel. If it works, existing dementia EEG archives gain an autonomic measure at no cost.

**Why it should work:** The R wave is periodic, has a stable shape within a person and a wide projection that is strongest with references near the neck, so it can be found by template matching even when it is smaller than the EEG. Behavioural-variant FTD shows altered processing of heart signals, with correlates in the insula and anterior cingulate \[P189\], so resting autonomic control could differ from AD (inference).

**Hypothesis:** Beat times can be recovered in at least half of the 88 people with a confidence that surrogate data do not reach, and in those people heart-rate variability is lower in FTD than in AD after adjusting for age, sex and mean heart rate.

**Signal and image processing:** Raw files only, since cleaning may remove the signal. Band-pass 5-35 Hz; build several derivations (A1-A2 reference if confirmed, T3, T4, T5, T6 and their differences) and an ICA component search. Find candidate beats by periodicity between 40 and 120 per minute, build a person-specific QRS template, and repeat matched filtering with a beat-interval prior. Accept a person only if the template is stable between recording halves and the detection score exceeds that of phase-randomised surrogates.

**Model:** A template detector with a hidden semi-Markov model of beat intervals; a trained network is not justified because the main data has no beat labels. Baseline: a standard QRS detector on the single best derivation. Ablations: without the interval prior; single channel against combined channels. Variability measures: RMSSD and SDNN over 5-minute windows, using only windows with a low share of interpolated beats.

**Evaluation:** Detector: sensitivity, positive predictive value and interval error in ms against the ECG of the second dataset, whose EEG sites TP7 and TP8 lie near the ears. Group comparison: linear model on log RMSSD with bootstrap interval over persons, with a report of who was excluded per group, because unequal detectability could create a false difference. The share of usable people is itself a result.

**Difference from the closest work:** \[P209\] detects and removes cardiogenic artefacts in single-channel EEG and names heart-rate features as a future possibility; \[P189\] recorded ECG alongside EEG in AD and bvFTD. I found no direct match in these searches for deriving beat intervals from ECG-free dementia EEG.

**Risks:** The cardiac field may be invisible in most people, and the reference of the raw files is contradictory in the record (Cz in the README, A1 A2 in the sidecar I opened). The validation dataset has young students, a different device and only four EEG channels; whether its EEG and ECG are synchronised is not specified. Heart drugs, arrhythmia and FTD subtype are not specified. The idea is refuted if fewer than half of the people pass the surrogate test, or if the detector fails against the ECG.

**First step:** In two days compute the autocorrelation of the 5-35 Hz envelope at the temporal channels for 20 raw recordings and look for a stable peak at 0.5-1.5 s that surrogates do not show. Stop if fewer than 10 of 20 show it, and move to one of the other ideas.

**Novelty check:** searches: “heartbeat detection from scalp EEG electrocardiogram artifact R-peak ECG-free”; “heart rate derived from EEG cardiac artifact dementia Alzheimer”; “cardiac field artifact EEG heart rate variability extracted from EEG without ECG”; “heart rate variability Alzheimer frontotemporal dementia autonomic dysfunction resting ECG”. Closest work: \[P209\], \[P189\]

## Ideas dropped

- **Multiverse analysis of reference, filtering and ICA choices for EEG slowing in this cohort** Already done on this cohort with 1,280 specifications, including referencing, ICA and alpha-band definition \[P128\].
- **Leakage audit and demographic baseline for classifiers on this cohort** Already covered by the validity-tiered review \[P18\] and by the demographic-baseline study that includes this cohort and a random-label control \[P14\].
- **Separating periodic and aperiodic activity to distinguish AD from FTD** Already done on a cohort with the same group sizes \[P2\] and with prefrontal channels of this dataset \[P103\].
- **Regression of MMSE from EEG across all groups** The labels do not support it: all controls have the same score of 30 and no patient reaches it, so a model can obtain a good correlation by detecting diagnosis alone. Within AD or FTD the numbers are small.

## References

- **P168** Pedro Velez-Pardo, Ricardo Montoya Monsalve, Daniel Vásquez et al. (2026). Selective 10-Hz photic driving deficit shared between Alzheimer's and frontotemporal dementia. *SSRN Electronic Journal*. <https://doi.org/10.2139/ssrn.7271529>
- **P222** Clément Blanc, Frédéric Dehais, Sébastien Scannella (2026). Individualized Gabor Flicker for Well-Tolerated Neural Entrainment During Working Memory. *bioRxiv (Cold Spring Harbor Laboratory)*. <https://doi.org/10.64898/2026.10.01.755870>
- **P181** Spencer Howie (2026). Dynamic Signatures of Dementia: Task-Augmented EEG Classification of Alzheimer's Disease. *Zenodo (CERN European Organization for Nuclear Research)*. <https://doi.org/10.5281/zenodo.19687980>
- **P97** Enrico Michele Salamone, Matteo Carpi, Giuseppe Noce et al. (2025). Abnormal electroencephalographic rhythms from quiet wakefulness to light sleep in Alzheimer’s disease patients with mild cognitive impairment. *Clinical Neurophysiology*. <https://doi.org/10.1016/j.clinph.2025.01.012>
- **P149** Tara Puspitarini Sani, Rebecca L. Bond, Charles R. Marshall et al. (2019). Sleep symptoms in syndromes of frontotemporal dementia and Alzheimer’s disease: A proof-of-principle behavioural study. *eNeurologicalSci*. <https://doi.org/10.1016/j.ensci.2019.100212>
- **P237** Champetier P, Albero C, Raposo Pereira F et al. (2026). Sleep-like slow waves during resting-state: A promising EEG biomarker of amyloid and neurodegeneration in preclinical Alzheimer's disease. *Alzheimer's & dementia : the journal of the Alzheimer's Association*. <https://doi.org/10.1002/alz.71514>
- **P90** Philipp Bomatter, Joseph Paillard, Pilar Garcés et al. (2024). Machine learning of brain-specific biomarkers from EEG. *EBioMedicine*. <https://doi.org/10.1016/j.ebiom.2024.105259>
- **P128** Jinwon Chang, Seo Ho Song (2026). Specification dependence of EEG theta/alpha ratio associations with cognitive impairment: a multiverse analysis. *bioRxiv (Cold Spring Harbor Laboratory)*. <https://doi.org/10.64898/2026.09.03.749187>
- **P44** Jouni Helminen (2026). Gauge-Invariant Pure-Phase Peierls Curl and Cross-Timescale Non-Abelian Commutators for Resting-State EEG in Alzheimer's Disease and Frontotemporal Dementia. *Zenodo (CERN European Organization for Nuclear Research)*. <https://doi.org/10.5281/zenodo.24972221>
- **P209** Neng-Tai Chiu, Stephanie Huwiler, Maria Laura Ferster et al. (2021). Get rid of the beat in mobile EEG applications: A framework towards automated cardiogenic artifact detection and removal in single-channel EEG. *Biomedical Signal Processing and Control*. <https://doi.org/10.1016/j.bspc.2021.103220>
- **P189** Hazelton JL, Della Bella G, Barttfeld P et al. (2025). Altered spatiotemporal brain dynamics of interoception in behavioural-variant frontotemporal dementia. *EBioMedicine*. <https://doi.org/10.1016/j.ebiom.2025.105614>
- **P18** Miltiadous A, Ntetska A, Aspiotis V et al. (2026). The AHEPA EEG benchmark: setting the standard for machine learning in dementia diagnosis, a scoping review. *Cognitive neurodynamics*. <https://doi.org/10.1007/s11571-026-10464-w> (full text read)
- **P14** Selçuk EN, Gülsevinçler E, Usal MR (2026). What does resting-state EEG add to age, sex and education? Demographic baselines, leakage control and external transfer in Alzheimer's disease classification. *Journal of neuroscience methods*. <https://doi.org/10.1016/j.jneumeth.2026.110969>
- **P2** Wang Z, Liu A, Yu J et al. (2024). The effect of aperiodic components in distinguishing Alzheimer's disease from frontotemporal dementia. *GeroScience*. <https://doi.org/10.1007/s11357-023-01041-8>
- **P7** Ghassemkhani K, Saroka KS, Dotta BT (2025). Evaluating EEG complexity and spectral signatures in Alzheimer's disease and frontotemporal dementia: evidence for rostrocaudal asymmetry. *npj aging*. <https://doi.org/10.1038/s41514-025-00243-y> (full text read)
- **P182** Aimilia Ntetska, Ανδρέας Μιλτιάδους, Markos G. Tsipouras et al. (2025). A Complementary Dataset of Scalp EEG Recordings Featuring Participants with Alzheimer’s Disease, Frontotemporal Dementia, and Healthy Controls, Obtained from Photostimulation EEG. *Data*. <https://doi.org/10.3390/data10050064>
- **P38** Marina Krylova, Sarah Alizadeh, Igor Izyurov et al. (2020). Evidence for modulation of EEG microstate sequence by vigilance level. *NeuroImage*. <https://doi.org/10.1016/j.neuroimage.2020.117393>
- **P186** Botchway BOA, Kousiappa I, Koupparis A et al. (2026). From brain waves to heartbeats: Exploring the combined role of electroencephalography and heart-rate variability in Alzheimer's disease diagnosis and management. *Journal of Alzheimer's disease : JAD*. <https://doi.org/10.1177/13872877261428636>
- **P103** Schwerin S, Dragovic SZ, Ostertag J et al. (2025). EEG features associated with Alzheimer's disease and Frontotemporal dementia are not reflected by processed indices used in anesthesia monitoring. *Journal of clinical monitoring and computing*. <https://doi.org/10.1007/s10877-025-01294-y>

## Scope and limits

The novelty check covers only the searches listed under each idea, made in Europe PMC and OpenAlex, and mostly abstracts could be read; \[P168\] has neither an abstract nor an open full text and is the main threat to the first idea. I read the tables, one recording sidecar and three event files, not the EEG signals themselves, so signal quality, the presence of alpha peaks and of cardiac signal are untested. The record contradicts itself on the reference and filter of the raw files, which should be asked of the authors before any topographic analysis. The README gives an MMSE standard deviation of 8.22 for FTD, but the FTD scores in the participants table lie between 18 and 27, which gives about 2.6; use the table. FTD subtype, education and medication are not specified. Kaggle was not searched because no key is set.

## Sources not fully scanned

Datasets may have been missed in these sources:

- `kaggle`: no Kaggle key (KAGGLE\_API\_TOKEN or KAGGLE\_USERNAME + KAGGLE\_KEY)
