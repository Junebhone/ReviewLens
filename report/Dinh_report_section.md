# ReviewLens, Part 2: Prompting Llama 3.1 8B for Review Sentiment Classification

Quoc Cuong Dinh

> **Note for merging.** This is my part of the team report. Its sections follow the guideline order so they can be dropped into the matching sections of `final_report.md` (3.2, my parts of 5 and 6, plus my references). Reference numbers [1]–[5] are the same as in the team draft; my new references start at [6]. Every number comes from `quoc_llama_prompting/results/`.

## 1. Introduction

### 1.1 Problem statement

Online sellers get far more product reviews than anyone can read, and the reviews that matter most (unhappy customers) are easy to miss. Our project, ReviewLens, reads a review and labels its sentiment as Negative, Neutral or Positive so a seller can find the negative ones quickly. The team solves the same problem in three ways. My part is the method that needs no training at all: I give a large language model (LLM), Llama 3.1 8B Instruct [3], a carefully written prompt and let it pick the label.

The question I wanted to answer is how far prompting alone can go on this task, and which parts of the prompt actually help. In particular, I compare zero-shot prompts (no examples) with few-shot prompts (a few labeled training reviews shown before the real review), with and without a short definition of each label. I also used a second LLM, Claude, to label 600 extra reviews so the team could check our models against labels that do not come from star ratings (Experiment 2).

### 1.2 Brief literature review

Sentiment classification of reviews is one of the oldest text classification tasks. Pang and Lee [6] survey the early work, which used hand-made features or bag-of-words classifiers, and they already point out that the "middle" class is the hard one because mixed reviews contain both positive and negative words. That matches what we see later: Neutral is the weakest class for every method.

Brown et al. [7] showed that a large language model can do a new task from a prompt that contains only an instruction and a few solved examples, with no weight updates. They called this in-context learning, and it is the basis of my method. Later work found that in-context learning is fragile. Zhao et al. [8] showed that few-shot accuracy can change a lot depending on which examples are chosen and in what order, and that models have a bias towards certain labels; they proposed calibration to fix this. Min et al. [9] found that the demonstrations mostly help by showing the model the label space and the output format, and much less by teaching the actual input-label mapping. Both papers made me expect that the number of examples, and which ones are drawn, would matter, so I tested several values of k and kept the example draw fixed with a seed.

For Experiment 2, the idea of using an LLM as an annotator comes from studies such as Gilardi et al. [10], who found that ChatGPT labels matched expert labels better than crowd workers did on several annotation tasks. We do not treat the AI labels as the truth, though; we use them as a second opinion that is independent of the star rating.

## 2. Dataset

All three members use the same data, prepared once by the team. The source is the Amazon Reviews 2023 dataset [1], [11] from the McAuley Lab at UC San Diego, downloaded from Hugging Face (https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023). We only use the Cell Phones & Accessories category (20,812,945 reviews). The text is cleaned (HTML, links, mentions and emojis removed), only reviews of 100–300 words are kept, duplicate texts are dropped, and stars are mapped to labels: 1–2 stars Negative, 3 stars Neutral, 4–5 stars Positive. A balanced sample of 50,000 reviews is split 80/10/10 with seed 42 (40,000 train, 5,000 validation, 5,000 test). Section 2 of the team report has the full details.

My method does not train on the 40,000 training reviews. I only use them as a pool to draw the few-shot examples from. For choosing between prompt designs I used a fixed subset of 600 validation reviews (200 per class) instead of all 5,000, because the long few-shot prompts are slow to run. The test set (5,000 reviews) was used only for the designs picked on validation.

For Experiment 2, the team also sampled 600 extra reviews (200 per star class) that are not in the 50,000. I labeled them with Claude (Section 3.5).

## 3. Methodology

### 3.1 Overview

Figure 1 shows the pipeline. There is no training step; the only things I change are the prompt and how I read the answer.

```mermaid
flowchart LR
    A[Review text] --> B[Build prompt<br/>system instruction<br/>+ optional label definitions<br/>+ optional k examples per class]
    E[(Training split<br/>examples, at most 150 words)] -.-> B
    B --> C[Llama 3.1 8B Instruct<br/>frozen, bfloat16<br/>greedy decoding, max 8 new tokens]
    C --> D[Raw output text]
    D --> F{Label extraction<br/>1. exact match<br/>2. first whole-word label<br/>3. else Invalid}
    F --> G[Negative / Neutral / Positive]
```

*Figure 1. Prompted classification pipeline. Dashed arrow: used only by the few-shot designs.*

### 3.2 Model and decoding settings

I used `meta-llama/Llama-3.1-8B-Instruct` [3], [12] from Hugging Face through the Transformers library [13]. The model is frozen and loaded in bfloat16 on one NVIDIA L4 GPU in Google Colab. Since this method does not train a network, there are no training hyperparameters; the settings that matter are:

| Setting | Value |
|---|---|
| Model | Llama 3.1 8B Instruct, 8.0 B parameters, no fine-tuning |
| Precision | bfloat16 (no quantization) |
| Decoding | greedy (no sampling), at most 8 new tokens |
| Batch size | 32 for zero-shot, 8 for few-shot (longer prompts) |
| Few-shot examples | k = 1, 2, 3, 5 or 7 per class, from training reviews of at most 150 words, seed 42 |
| Validation subset for design choice | 600 reviews (200 per class) |

Greedy decoding makes the output deterministic, so running the same prompt again gives the same label.

### 3.3 Prompt designs

Every prompt uses Llama's chat template. The system message says: *"You are a sentiment classifier for e-commerce product reviews. Read the customer review and classify its overall sentiment as Positive, Neutral, or Negative."* The review is put in triple quotes in the user message, and both the system and user messages end with *"Return only one label: Positive, Neutral, or Negative."*

I varied the prompt along two axes:

- **Examples.** Zero-shot (no examples) or few-shot with k labeled training reviews per class. The examples are given as earlier user/assistant turns, so the model sees what a correct answer looks like (just the label). I kept examples to 150 words or less so the prompt would not get too long.
- **Label definitions.** Optionally, the system message adds one line per label:
  - Positive: mainly satisfied with the product or purchase.
  - Neutral: mixed or lukewarm; the product is acceptable but has clear drawbacks, or praise and complaints are roughly balanced.
  - Negative: mainly dissatisfied; the product failed or the customer would not recommend it.

I added the definitions because the plain zero-shot model almost never chose Neutral for 3-star reviews (Section 4), and I wanted to see if telling it what Neutral means would help.

This gives eight designs: zero-shot, zero-shot + definitions, few-shot with k = 1, 2, 3, 5, 7, and few-shot k = 5 + definitions.

### 3.4 Label extraction

The model does not always answer with just one word, so I need a fixed rule to turn the output into a label. The output is stripped of whitespace, quotes, punctuation and markdown, lower-cased and compared with the three labels. If that does not match, I take the first whole word that is a label (case-insensitive), so "The sentiment is positive" becomes Positive but "Unpositive" does not. If neither works, the prediction is Invalid and counts as wrong. The QLoRA method in the team report uses the same rule.

### 3.5 Model selection and statistical tests

All eight designs were run on the same 600 validation reviews. The plan was to take the best zero-shot design and the best few-shot design to the test set, plus plain zero-shot as the baseline, and to use the better of the two on validation as my final model.

Because the validation set is small, I did not want to pick a design just because it was ahead by a tiny amount. So I compared the final design with each other design in pairs, on the same reviews, using:

- a 95% bootstrap confidence interval [14] for the difference in macro-F1 (2,000 resamples of the 600 reviews), and
- an exact McNemar test [15], which only looks at reviews where one design is right and the other is wrong.

### 3.6 AI-assisted labeling for Experiment 2

The 600 extra reviews were labeled with Claude Haiku 5.5 (`claude-haiku-5-5`) [16] through the Anthropic API. The reviews were shuffled so each batch mixed classes and sent in batches of 10, without the star rating. The prompt gave the same kind of label definitions as above and asked for a JSON list of `{id, label}` pairs. If a batch came back incomplete, the missing reviews were retried one at a time. All 600 reviews got a valid label. The saved labels are on the team's GitHub so the notebook can be rerun without an API key.

### 3.7 Evaluation

Following the team plan, I report per-class precision, recall and F1, and macro- and micro-averaged scores. Macro-F1 is the main metric because it weights the three classes equally. Confusion matrices are shown as row percentages to see which classes get mixed up. Since every review gets exactly one label, micro-precision, micro-recall and micro-F1 are all equal to accuracy.

## 4. Results

### 4.1 Choosing the prompt design (validation, 600 reviews)

| Design | Macro-F1 | Neutral recall | Neutral F1 |
|---|---|---|---|
| Zero-shot | 0.680 | 0.345 | 0.444 |
| Zero-shot + definitions | 0.747 | 0.590 | 0.615 |
| Few-shot, k = 1 | 0.761 | 0.565 | 0.621 |
| Few-shot, k = 2 | 0.755 | 0.485 | 0.584 |
| Few-shot, k = 3 | 0.777 | 0.570 | 0.640 |
| Few-shot, k = 5 | 0.797 | 0.660 | 0.689 |
| Few-shot, k = 7 | 0.760 | 0.490 | 0.592 |
| **Few-shot, k = 5 + definitions** | **0.800** | **0.690** | **0.699** |

*Table 1. All eight prompt designs on the 600 validation reviews. No design produced an invalid output.*

![Validation macro-F1 of the eight designs](../quoc_llama_prompting/figures/validation_selection.png)

*Figure 2. Validation macro-F1 for each prompt design.*

The best zero-shot design is zero-shot + definitions (0.747) and the best few-shot design is k = 5 + definitions (0.800), which became my final model. It uses 15 examples, and its prompts are 2,874 tokens long on average.

The paired tests (Table 2) show that the final design is clearly better than zero-shot, zero-shot + definitions and few-shot k = 1, 2 and 7 (both tests agree). Against k = 3 the confidence interval just excludes zero but the McNemar test does not (p = 0.12), so that gap is borderline. The difference to plain k = 5 is only +0.003 and the confidence interval includes zero, so the definitions were a tie-break here, not a proven improvement.

| Final design vs. | Macro-F1 difference | 95% CI | McNemar p |
|---|---|---|---|
| Zero-shot | +0.120 | +0.090 to +0.153 | < 0.001 |
| Zero-shot + definitions | +0.053 | +0.028 to +0.079 | < 0.001 |
| Few-shot, k = 3 | +0.023 | +0.003 to +0.046 | 0.12 |
| Few-shot, k = 5 | +0.003 | −0.007 to +0.013 | 1.00 |
| Few-shot, k = 7 | +0.040 | +0.014 to +0.065 | 0.03 |

*Table 2. Paired comparison on the validation reviews (k = 1 and k = 2 are also significantly worse; see `validation_paired_tests.csv`).*

### 4.2 Experiment 1: test set (5,000 reviews)

| Design | Macro-P | Macro-R | Macro-F1 | Micro-F1 |
|---|---|---|---|---|
| Zero-shot (baseline) | 0.721 | 0.699 | 0.677 | 0.699 |
| Zero-shot + definitions | 0.767 | 0.756 | 0.756 | 0.756 |
| **Few-shot k = 5 + definitions (final)** | **0.789** | **0.782** | **0.783** | **0.782** |

*Table 3. Test-set scores for the three designs taken to the test set.*

| Design | Negative P / R / F1 | Neutral P / R / F1 | Positive P / R / F1 |
|---|---|---|---|
| Zero-shot | 0.592 / 0.959 / 0.732 | 0.641 / 0.324 / 0.430 | 0.931 / 0.813 / 0.868 |
| Zero-shot + definitions | 0.707 / 0.880 / 0.784 | 0.657 / 0.605 / 0.630 | 0.939 / 0.782 / 0.853 |
| Few-shot k = 5 + definitions | 0.737 / 0.846 / 0.788 | 0.688 / 0.663 / 0.675 | 0.943 / 0.836 / 0.886 |

*Table 4. Per-class precision, recall and F1 on the test set.*

| True class | Zero-shot: Neg / Neu / Pos | Final: Neg / Neu / Pos |
|---|---|---|
| Negative | 95.9 / 3.5 / 0.5 | 84.6 / 14.6 / 0.7 |
| Neutral | **62.1** / 32.4 / 5.5 | **29.3** / 66.3 / 4.3 |
| Positive | 4.1 / 14.6 / 81.3 | 0.9 / 15.5 / 83.6 |

*Table 5. Test confusion matrices in row percentages (rows: star label; columns: prediction).*

Validation and test agree closely: 0.680 vs 0.677 for zero-shot, 0.747 vs 0.756 with definitions, and 0.800 vs 0.783 for the final design.

**Output format.** On the test set, plain zero-shot gave a bare label 4,482 times out of 5,000 and needed the fallback rule for the other 518. Zero-shot + definitions needed the fallback for 4,556 outputs, because it nearly always wrote an explanation after the label, and one output had no label at all. The final few-shot design gave a bare label in 4,996 of 5,000 cases.

### 4.3 Experiment 2: 600 AI-labeled reviews

Claude labeled 260 reviews Negative, 169 Neutral and 171 Positive, so it is not balanced like the star labels (200 each). Claude agrees with the star labels at macro-F1 0.746 (Cohen's kappa 0.62).

| Final model scored against | Macro-F1 | Negative F1 | Neutral F1 | Positive F1 |
|---|---|---|---|---|
| Claude's labels | **0.879** | 0.900 | 0.802 | 0.934 |
| Star labels (same 600 reviews) | 0.788 | 0.802 | 0.684 | 0.878 |

*Table 6. Experiment 2 results for the final prompt design.*

Against Claude's labels, Neutral recall is 86.4% and the biggest error is 15.4% of Claude-Negative reviews predicted Neutral; no review is confused between Negative and Positive.

### 4.4 Inference cost

| Design | Mean prompt tokens | Seconds per review | Full test set (5,000) |
|---|---|---|---|
| Zero-shot | 266 | 0.119 | about 10 min |
| Zero-shot + definitions | 321 | 0.142 | about 12 min |
| Few-shot k = 5 + definitions | 2,874 | 1.131 | about 94 min |

*Table 7. Inference cost on one NVIDIA L4, measured on 300 test reviews (100 per class) after a warm-up batch. Three repeated runs agreed within 3%. There is no training time.*

## 5. Discussion

**Per-class results.** Positive is the easiest class for every design (F1 0.853–0.886), and its precision is very high (above 0.93): when the model says Positive it is almost always right. Its recall is lower (0.78–0.84) because 15–20% of 4–5 star reviews are called Neutral. Many of these are 4-star reviews that praise the product but list a complaint, so calling them Neutral is not unreasonable.

Negative has the opposite pattern. Plain zero-shot has very high Negative recall (0.959) but low precision (0.592), which means it labels too many reviews Negative. Table 5 shows where they come from: 62% of Neutral (3-star) reviews are predicted Negative. This looks like the label bias described by Zhao et al. [8]. A 3-star review usually talks about a problem, and the model seems to treat any complaint as negative.

Neutral is the hard class, as Pang and Lee [6] would predict. Zero-shot finds only 32% of Neutral reviews (F1 0.430). Adding the label definitions nearly doubles Neutral recall to 60.5% and lifts macro-F1 from 0.677 to 0.756, without any examples. Adding 15 examples raises Neutral recall further to 66.3% and macro-F1 to 0.783. The final design is also more balanced overall: Negative precision goes up from 0.592 to 0.737 because it stops dumping Neutral reviews into Negative. Still, the main error remains: 29.3% of Neutral reviews are predicted Negative, which is 489 of the final model's 1,090 test errors.

**What the examples do.** The few-shot designs changed the output format a lot: almost every output became a bare label, while zero-shot + definitions almost always explained itself. This agrees with Min et al. [9], who found that demonstrations teach the model the format and label space. More examples did not always help. Validation macro-F1 went up from k = 1 to k = 5 and then dropped at k = 7 (0.760), and k = 2 was slightly worse than k = 1. In a side check I also redrew the k = 3 examples with four other random seeds and got validation macro-F1 between 0.749 and 0.779, which is about as big a range as changing k. So, like Zhao et al. [8] reported, which examples are shown matters about as much as how many. The k = 7 drop might be one such unlucky draw, and I cannot separate the two effects with one draw per k.

**Was the selection fair?** I picked one design out of eight on 600 validation reviews, so there is some risk of overfitting to those reviews. The test results suggest this risk is small: the final design scored 0.800 on validation and 0.783 on the unseen test set, and the ranking of the three designs stayed the same.

**Stars vs AI labels.** The final model agrees much more with Claude (0.879) than with the star labels of the same reviews (0.788). Both LLMs treat many 3-star reviews as negative: Claude labeled 260 reviews Negative where the stars say 200. I think part of what counts as an "error" against star labels is noise in the stars themselves, since a customer can give 3 stars while writing a clearly unhappy review. But the 0.879 is agreement between two LLMs that may share the same tendencies, not accuracy against a human ground truth, so it should not be read as "the model is 88% correct".

**Cost.** The method needs no labeled data and no training, which is its main advantage. The price is paid at inference time: the final prompt is about 11 times longer than the zero-shot prompt and about 9.5 times slower (1.13 vs 0.12 seconds per review). For a seller who has to screen thousands of reviews, the zero-shot + definitions design is a reasonable cheaper option, since it gets most of the gain (0.756) at about one-eighth of the cost.

**Compared with the other two methods.** My final design ties with fine-tuned BERT on test macro-F1 (0.783 each) and is behind Llama + QLoRA (0.838), which uses the same model fine-tuned on the 40,000 training reviews. The team discussion covers this comparison in detail.

**Limitations and future work.** I used one fixed draw of examples per k and one seed, so I did not measure how much the score varies between draws. Model selection used only 600 validation reviews. The AI labels come from one model with no human check. Based on these results, I would try:

1. Choosing examples by similarity to the input review (retrieval) instead of at random, and picking several hard Neutral examples on purpose, since Neutral vs Negative is the main error.
2. Averaging over several example draws, or calibrating the label probabilities as in [8], to reduce the bias towards Negative.
3. Reading the label from the model's next-token probabilities instead of generated text, which would remove the need for the fallback rule and would allow a threshold for Neutral.
4. Having humans label a sample of the 600 Experiment 2 reviews, so we can tell whether the stars or Claude are closer to the truth.

## 6. Conclusion

I classified Amazon review sentiment by prompting Llama 3.1 8B Instruct with no training and compared eight prompt designs. The best design, five examples per class plus one-line label definitions, reached test macro-F1 0.783, up from 0.677 for plain zero-shot. Most of the improvement came from fixing the Neutral class, which zero-shot mostly labeled as Negative; label definitions alone gave a large part of the gain, and examples added the rest along with a cleaner output format. Neutral is still the weakest class, and 29% of 3-star reviews are still predicted Negative. On the 600 reviews labeled by Claude, the model agreed with the AI labels (0.879) much more than with the star labels (0.788), which suggests that some 3-star reviews are actually negative in text. Prompting does not need labeled data, but its long few-shot prompt makes it about ten times slower than zero-shot at inference time.

## References

[1] Y. Hou, J. Li, Z. He, A. Yan, X. Chen, and J. McAuley, "Bridging language and items for retrieval and recommendation," arXiv:2403.03952, 2024.

[2] J. Devlin, M.-W. Chang, K. Lee, and K. Toutanova, "BERT: Pre-training of deep bidirectional transformers for language understanding," in *Proc. NAACL-HLT*, 2019, pp. 4171–4186.

[3] A. Grattafiori et al., "The Llama 3 herd of models," arXiv:2407.21783, 2024.

[4] T. Dettmers, A. Pagnoni, A. Holtzman, and L. Zettlemoyer, "QLoRA: Efficient finetuning of quantized LLMs," in *Proc. NeurIPS*, 2023.

[5] E. J. Hu et al., "LoRA: Low-rank adaptation of large language models," in *Proc. ICLR*, 2022.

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
