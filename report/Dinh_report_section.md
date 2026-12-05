# ReviewLens, Part 2: Prompting Llama 3.1 8B for Review Sentiment Classification

Quoc Cuong Dinh

> **Note for merging.** My part of the team report, in the guideline section order. References [1]–[5] match the team draft; mine start at [6]. All numbers come from `quoc_llama_prompting/results/`.

## 1. Introduction

Online sellers get far more reviews than anyone can read, and the unhappy ones are easy to miss. ReviewLens labels each review Negative, Neutral or Positive. Our team solves this one task in three ways; my part is the method with no training at all: I prompt Llama 3.1 8B Instruct [3] and let it pick the label. I wanted to find out how far prompting alone can go, and which parts of the prompt actually help.

Pang and Lee [6] already noted that the middle class is the hard one in review sentiment, because mixed reviews contain both positive and negative words. Brown et al. [7] showed that a large language model (LLM) can learn a task from an instruction and a few solved examples in the prompt, with no weight updates (in-context learning). Later work showed this is fragile: Zhao et al. [8] found that accuracy changes a lot with the choice and order of examples and that models are biased towards some labels, and Min et al. [9] found that examples mostly teach the output format and label space rather than the input-label mapping. So I expected the number of examples, and which ones are drawn, to matter. For Experiment 2 I used an LLM as an annotator, following studies such as Gilardi et al. [10], who found ChatGPT annotations matched experts better than crowd workers did.

## 2. Dataset

We all use the same split of the Amazon Reviews 2023 dataset [1], [11] (Cell Phones & Accessories, https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023): 50,000 balanced reviews of 100–300 words, labeled from stars (1–2 Negative, 3 Neutral, 4–5 Positive), split 40,000 / 5,000 / 5,000 (see Section 2 of the team report). My method only uses the training split as a pool of examples. To choose between prompts I used a fixed subset of 600 validation reviews (200 per class) because long prompts are slow. For Experiment 2, 600 extra reviews (200 per star class) outside the 50,000 were labeled by Claude.

## 3. Methodology

```mermaid
flowchart LR
    A[Review text] --> B[Prompt: instruction<br/>+ optional label definitions<br/>+ optional k examples per class]
    E[(Training split<br/>examples ≤ 150 words)] -.-> B
    B --> C[Llama 3.1 8B Instruct<br/>frozen, bfloat16<br/>greedy, max 8 new tokens]
    C --> F{Label extraction<br/>exact match, else first<br/>whole-word label, else Invalid}
    F --> G[Negative / Neutral / Positive]
```

*Figure 1. Prompted classification pipeline (dashed: few-shot designs only).*

**Model.** `Llama-3.1-8B-Instruct` [3], [12], loaded through Hugging Face Transformers [13] in bfloat16 on one NVIDIA L4. Nothing is trained, so there are no training hyperparameters. Decoding is greedy with at most 8 new tokens, so results are deterministic. Batch size is 32 for zero-shot and 8 for few-shot.

**Prompt designs.** The system message asks the model to classify the review's overall sentiment, and both system and user messages end with *"Return only one label: Positive, Neutral, or Negative."* I varied two things. (1) *Examples:* none (zero-shot) or k = 1, 2, 3, 5, 7 training reviews per class (at most 150 words, drawn with seed 42), given as earlier user/assistant turns. (2) *Label definitions:* optionally one line per label, e.g. Neutral = "mixed or lukewarm; the product is acceptable but has clear drawbacks, or praise and complaints are roughly balanced." This gives eight designs.

**Label extraction.** The output is stripped of punctuation and markdown, lower-cased and matched exactly to a label; otherwise the first whole-word label is used ("The sentiment is positive" → Positive); otherwise it is Invalid and counted as wrong.

**Selection.** All eight designs ran on the 600 validation reviews. The best zero-shot and best few-shot designs, plus plain zero-shot as a baseline, went to the test set, and the better one on validation is my final model. Because 600 reviews is small, I compared the final design with each other design using a 95% bootstrap CI [14] of the macro-F1 difference (2,000 resamples) and an exact McNemar test [15].

**AI labeling.** Claude Haiku 5.5 [16] labeled the 600 Experiment 2 reviews through the API, in shuffled batches of 10, without star ratings, returning JSON. All 600 got a valid label.

**Evaluation.** Per-class precision, recall and F1, and macro- and micro-averages; macro-F1 is the main metric. Micro-F1 equals accuracy because each review gets one label.

## 4. Results

| Validation design (600 reviews) | Macro-F1 | Neutral F1 |
|---|---|---|
| Zero-shot | 0.680 | 0.444 |
| Zero-shot + definitions | 0.747 | 0.615 |
| Few-shot k = 1 / 2 / 3 | 0.761 / 0.755 / 0.777 | 0.621 / 0.584 / 0.640 |
| Few-shot k = 5 / 7 | 0.797 / 0.760 | 0.689 / 0.592 |
| **Few-shot k = 5 + definitions** | **0.800** | **0.699** |

*Table 1. Prompt designs on validation (k = examples per class).*

The final design is **few-shot k = 5 + definitions** (15 examples, 2,874 prompt tokens on average). It is significantly better than both zero-shot designs and k = 1, 2 and 7 (e.g. +0.053 over zero-shot + definitions, CI +0.028 to +0.079, McNemar p < 0.001). Against k = 3 the gap is borderline (+0.023, CI +0.003 to +0.046, p = 0.12), and against plain k = 5 there is no real difference (+0.003, CI −0.007 to +0.013, p = 1.0), so the definitions were only a tie-break.

| Test set (5,000 reviews) | Zero-shot | Zero-shot + definitions | **Final** |
|---|---|---|---|
| Negative P / R / F1 | 0.592 / 0.959 / 0.732 | 0.707 / 0.880 / 0.784 | 0.737 / 0.846 / 0.788 |
| Neutral P / R / F1 | 0.641 / 0.324 / 0.430 | 0.657 / 0.605 / 0.630 | 0.688 / 0.663 / 0.675 |
| Positive P / R / F1 | 0.931 / 0.813 / 0.868 | 0.939 / 0.782 / 0.853 | 0.943 / 0.836 / 0.886 |
| Macro-F1 / Micro-F1 | 0.677 / 0.699 | 0.756 / 0.756 | **0.783** / 0.782 |
| Seconds per review | 0.119 | 0.142 | 1.131 |

*Table 2. Test results per class (P = precision, R = recall), and inference time on one L4 (300 test reviews, three runs within 3%).*

| True class | Zero-shot: Neg / Neu / Pos | Final: Neg / Neu / Pos |
|---|---|---|
| Negative | 95.9 / 3.5 / 0.5 | 84.6 / 14.6 / 0.7 |
| Neutral | **62.1** / 32.4 / 5.5 | **29.3** / 66.3 / 4.3 |
| Positive | 4.1 / 14.6 / 81.3 | 0.9 / 15.5 / 83.6 |

*Table 3. Test confusion matrices, % of each true (star) class.*

Validation and test agree closely (0.800 vs 0.783 for the final design). Few-shot outputs were a bare label 4,996 of 5,000 times; zero-shot + definitions nearly always added an explanation, so 4,556 outputs needed the fallback rule (one was Invalid).

**Experiment 2.** Claude labeled 260 reviews Negative, 169 Neutral and 171 Positive, and agrees with the stars at macro-F1 0.746 (Cohen's kappa 0.62). My final model reaches macro-F1 **0.879** against Claude's labels (Neutral F1 0.802) but 0.788 against the star labels of the same 600 reviews.

## 5. Discussion

**Per class.** Positive is the easiest class (F1 0.853–0.886) with precision above 0.93, but 15–20% of 4–5 star reviews are called Neutral, often 4-star reviews that list a complaint. Plain zero-shot has very high Negative recall (0.959) but low precision (0.592) because it sends 62% of Neutral reviews to Negative (Table 3), the kind of label bias Zhao et al. [8] describe: any complaint seems to make a review "negative". Neutral is the hard class, as Pang and Lee [6] would expect. Definitions alone nearly double Neutral recall (32% → 60%) and lift macro-F1 from 0.677 to 0.756; the examples raise Neutral recall to 66% and macro-F1 to 0.783, and Negative precision rises to 0.737 because fewer Neutral reviews land there. Still, 29% of Neutral reviews are predicted Negative, 489 of the final model's 1,090 errors.

**What the examples do.** Examples mostly fixed the output format (bare labels), matching Min et al. [9]. More examples did not always help: k = 7 dropped to 0.760. When I redrew the k = 3 examples with four other seeds, validation macro-F1 ranged from 0.749 to 0.779, so *which* examples are drawn matters about as much as *how many*, as [8] found. With one draw per k I cannot fully separate the two.

**Stars vs AI labels.** The model agrees much more with Claude (0.879) than with the stars (0.788), and both LLMs read many 3-star reviews as negative. I think part of the "error" against stars is label noise, since a customer can give 3 stars and still write a clearly unhappy review. But 0.879 is agreement between two LLMs, not accuracy against human labels.

**Cost.** Prompting needs no labeled data or training, but the final prompt is about 11 times longer than zero-shot and 9.5 times slower (1.13 vs 0.12 s per review). Zero-shot + definitions gets most of the gain (0.756) at about one-eighth of the cost. My final design ties fine-tuned BERT (0.783) and is behind QLoRA (0.838); the team discussion compares the methods.

**Limitations and future work.** One example draw per k, one seed, design choice on only 600 reviews, and AI labels with no human check. I would next try (1) retrieving examples similar to the input and adding hard Neutral examples, (2) calibration [8] or averaging over example draws to reduce the Negative bias, (3) reading the label from next-token probabilities instead of generated text, and (4) human labels for part of the Experiment 2 set.

## 6. Conclusion

Prompting Llama 3.1 8B Instruct with no training reached test macro-F1 0.783 with five examples per class and label definitions, up from 0.677 zero-shot. Most of the gain came from the Neutral class, which zero-shot mostly called Negative; definitions gave a large part of it and examples added the rest plus a cleaner output format. Neutral is still the weakest class. The model agreed far more with Claude's labels than with the stars, suggesting some 3-star reviews are negative in text. The best prompt is about ten times slower than zero-shot.

## References

[1] Y. Hou, J. Li, Z. He, A. Yan, X. Chen, and J. McAuley, "Bridging language and items for retrieval and recommendation," arXiv:2403.03952, 2024.

[3] A. Grattafiori et al., "The Llama 3 herd of models," arXiv:2407.21783, 2024.

[6] B. Pang and L. Lee, "Opinion mining and sentiment analysis," *Found. Trends Inf. Retr.*, vol. 2, no. 1–2, pp. 1–135, 2008.

[7] T. B. Brown et al., "Language models are few-shot learners," in *Proc. NeurIPS*, 2020, pp. 1877–1901.

[8] Z. Zhao, E. Wallace, S. Feng, D. Klein, and S. Singh, "Calibrate before use: Improving few-shot performance of language models," in *Proc. ICML*, 2021, pp. 12697–12706.

[9] S. Min et al., "Rethinking the role of demonstrations: What makes in-context learning work?" in *Proc. EMNLP*, 2022, pp. 11048–11064.

[10] F. Gilardi, M. Alizadeh, and M. Kubli, "ChatGPT outperforms crowd workers for text-annotation tasks," *Proc. Natl. Acad. Sci. U.S.A.*, vol. 120, no. 30, Art. no. e2305016120, 2023.

[11] McAuley Lab, "Amazon-Reviews-2023," Hugging Face Datasets, 2024. [Online]. Available: https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023

[12] Meta, "Llama-3.1-8B-Instruct," Hugging Face, 2024. [Online]. Available: https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct

[13] T. Wolf et al., "Transformers: State-of-the-art natural language processing," in *Proc. EMNLP: System Demonstrations*, 2020, pp. 38–45.

[14] B. Efron and R. J. Tibshirani, *An Introduction to the Bootstrap*. New York, NY, USA: Chapman & Hall, 1993.

[15] Q. McNemar, "Note on the sampling error of the difference between correlated proportions or percentages," *Psychometrika*, vol. 12, no. 2, pp. 153–157, 1947.

[16] Anthropic, "Models overview," Claude Docs. [Online]. Available: https://docs.anthropic.com/en/docs/about-claude/models
