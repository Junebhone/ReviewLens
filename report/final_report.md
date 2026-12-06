---
title: "ReviewLens: Comparing Fine-Tuned BERT, Prompted Llama 3.1 and QLoRA Fine-Tuned Llama 3.1 for Sentiment Classification of Product Reviews"
author: "Bhone Kyaw Si Hein, Quoc Cuong Dinh, Longqi Sun"
date: "EDS 6352 Natural Language Processing, Fall 2026"
---

**Abstract.** Online sellers receive more reviews than they can read, and the reviews that need a response are easy to miss. We classify Amazon cell-phone and accessory reviews as Negative, Neutral or Positive with three methods that share one dataset, one split and one evaluation: a fine-tuned BERT classifier, Llama 3.1 8B Instruct prompted with no training, and the same Llama model fine-tuned with QLoRA. On 5,000 held-out test reviews, QLoRA reaches a macro-F1 of 0.838 while training only 0.52% of the model's weights. Fine-tuned BERT and the best prompt (five examples per class plus label definitions) both reach 0.783 and cannot be separated statistically, but BERT is about 380 times faster per review. Neutral is the weakest class for every method and is confused mainly with Negative. On 600 further reviews labeled by a second language model from the text alone, the prompted model agrees more with those labels (0.879) than with the star labels (0.788), while the two fine-tuned models score about the same against both. This suggests that part of the Neutral error comes from the star labels themselves.

# 1. Introduction

**Problem statement.** A seller with thousands of product reviews needs to find the unhappy customers quickly. ReviewLens reads one review and assigns it a sentiment label: Negative, Neutral or Positive. The task is a three-class text classification problem, and the practical question is which kind of model to use for it. We answer that question by solving the same problem in three ways, on identical data, and comparing quality and cost.

**Background.** Sentiment classification of reviews is a long-studied task, and the middle class is known to be the difficult one: a mixed review contains both praise and complaints, so word-level evidence points in two directions [1]. Three families of methods are now common, and they differ in how much training they need.

The first is to fine-tune a pretrained encoder. BERT learns bidirectional contextual representations from unlabeled text and is adapted to classification by adding one output layer and updating all weights on labeled data [2]. It is small by current standards and is the usual supervised baseline.

The second is to prompt a large language model (LLM), in our case Llama 3.1 8B Instruct [3], without training it. Brown et al. [4] showed that an LLM can perform a task from an instruction and a few solved examples placed in the prompt, which is called in-context learning. Later work showed that this is fragile. Zhao et al. [5] found that results change with the choice and order of the examples and that models are biased towards some labels. Min et al. [6] found that the examples mostly teach the output format and the label space, not the mapping from input to label. We therefore expected both the number of examples and the particular examples drawn to matter.

The third is to fine-tune the LLM cheaply. LoRA freezes the pretrained weights and trains small low-rank matrices added to selected layers [7]. QLoRA additionally stores the frozen model in 4-bit precision, so an 8-billion-parameter model can be fine-tuned on a single GPU [8].

Finally, LLMs are increasingly used as annotators. Gilardi et al. [9] found that ChatGPT annotations matched expert labels better than crowd workers did. We use this idea in a second experiment to ask whether our conclusions depend on where the labels come from.

**Contributions.** (1) A controlled comparison of the three methods on one balanced dataset with a shared split. (2) A study of eight prompt designs, with paired significance tests. (3) A QLoRA model that uses exactly the zero-shot prompt, so the effect of fine-tuning is isolated. (4) A second evaluation against labels produced by another LLM from the review text alone.

# 2. Dataset

**Source.** We use Amazon Reviews 2023 from the McAuley Lab at UC San Diego [10], distributed on Hugging Face [11] (https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023). We use only the Cell Phones & Accessories category, which contains 20,812,945 reviews. Each review has free text and a rating of 1 to 5 stars.

**Preprocessing.** The same code prepares the data for all three methods. (1) We decode HTML entities and remove HTML tags, links, @ mentions and symbols, # symbols and emojis, then collapse whitespace. (2) We keep reviews of 100 to 300 words, which leaves 1,124,898 reviews. (3) We drop 14,880 duplicate texts (ignoring case), leaving 1,110,018. (4) We map stars to labels: 1 or 2 stars is Negative, 3 stars is Neutral, and 4 or 5 stars is Positive. Tokenization is done by each model's own tokenizer and is not a separate preparation step. The models see only the review text and never the rating.

**Sampling and split.** The eligible reviews are strongly skewed towards Positive (Table 1). We draw a uniform random sample from each class to obtain a balanced set of 50,000 reviews, then make a stratified 80/10/10 split with seed 42: 40,000 training, 5,000 validation and 5,000 test reviews. Every split holds each class in equal number to within one review (for example, the test set has 1,667 Negative, 1,667 Neutral and 1,666 Positive reviews). All three methods use the same review IDs in each split, and the notebooks check that the splits are disjoint.

| Class | Stars | Eligible reviews | Sampled | Train | Validation | Test |
|---|---|---:|---:|---:|---:|---:|
| Negative | 1–2 | 242,651 | 16,667 | 13,333 | 1,667 | 1,667 |
| Neutral | 3 | 130,827 | 16,667 | 13,334 | 1,666 | 1,667 |
| Positive | 4–5 | 736,540 | 16,666 | 13,333 | 1,667 | 1,666 |

: Table 1. Class distribution before and after balanced sampling, and the shared split.

**Experiment 2 set.** A further 200 reviews per star class (600 in total, outside the 50,000) were labeled by Claude Haiku 5.5 [12] through its API. The reviews were shuffled and sent in batches of 10 without the star rating, and the model returned one label per review. All 600 received a valid label. The AI labels are not balanced: 260 Negative, 169 Neutral and 171 Positive. The AI labels and the star labels agree only moderately, with macro-F1 0.746 and Cohen's kappa [13] of 0.62. This gap is itself a result, and we return to it in the discussion.

# 3. Methodology

Figure 1 shows the three pipelines. They share the input (cleaned review text), the label set and the evaluation, and differ only in the model and how it is adapted. Table 2 lists the settings of each method.

## 3.1 Fine-tuned BERT

We use `bert-base-uncased` [2], [14] through `BertForSequenceClassification` in Hugging Face Transformers [15]. The model encodes the review, passes the pooled `[CLS]` representation through a three-class linear head and returns one logit per label; the prediction is the label with the largest logit. All BERT and classifier weights are trained with unweighted cross-entropy loss, which is appropriate because the classes are balanced.

The tokenizer truncates at 384 tokens and pads dynamically within each batch. In the training split the median review is 163 tokens and the 95th percentile is 307; only 0.18% of reviews are longer than 384 tokens, so the limit keeps almost all text while avoiding wasted padding. We train for three epochs with AdamW [16], learning rate 2e-5, batch size 16, weight decay 0.01 and 750 linear warm-up steps (10% of the 7,500 steps). The model is evaluated on the full validation set after every epoch, and the checkpoint with the best validation macro-F1 is kept. The hyperparameters were fixed in advance and not tuned. The test set was used only after training and selection were complete.

![Figure 1. The three classification pipelines. Colored boxes are the pretrained models; the text in each box states what is trained.](figures/fig1_pipelines.png){width=90%}

| Setting | Fine-tuned BERT | Prompted Llama | Llama + QLoRA |
|---|---|---|---|
| Pretrained model | `bert-base-uncased` | `Llama-3.1-8B-Instruct` | `Llama-3.1-8B-Instruct` |
| Model precision | 32-bit, mixed-precision training | bfloat16 | 4-bit NF4, double quantization |
| Weights trained | all (about 110 M) | none | 41,943,040 (0.52% of 8.07 B) |
| Input | text, at most 384 tokens | chat prompt, 2,874 tokens on average | chat prompt, 266 tokens on average |
| Output | 3 logits, argmax | generated text, at most 8 tokens | generated text, at most 8 tokens |
| Epochs / steps | 3 / 7,500 | – | 1 / 2,500 |
| Batch size | 16 | 8 (inference) | 16 |
| Optimizer | AdamW | – | 8-bit paged AdamW |
| Learning rate | 2e-5, linear decay | – | 2e-4, cosine decay |
| Warm-up steps | 750 | – | 100 |
| Other | weight decay 0.01 | k = 5 examples per class, greedy decoding | LoRA r = 16, α = 32, dropout 0.05 |
| Seed | 42 | 42 | 42 |
| GPU (Google Colab) | NVIDIA L4 | NVIDIA L4 | NVIDIA A100, 80 GB |

: Table 2. Models and hyperparameters of the three final systems.

## 3.2 Prompted Llama 3.1 8B

We use `Llama-3.1-8B-Instruct` [3], [17] in bfloat16 with no training. Decoding is greedy with at most 8 new tokens, so the output is deterministic.

**Prompt designs.** The system message asks the model to classify the overall sentiment of the review, and both the system and the user message end with the sentence *"Return only one label: Positive, Neutral, or Negative."* We vary two things. The first is the *examples*: none (zero-shot), or k = 1, 2, 3, 5 or 7 training reviews per class, each of at most 150 words, drawn with seed 42 and given as earlier user and assistant turns. Examples come only from the training split. The second is *label definitions*: optionally one line per label is added to the system message, for example Neutral = "mixed or lukewarm; the product is acceptable but has clear drawbacks, or praise and complaints are roughly balanced." This gives eight designs.

**Label extraction.** The generated text is stripped of whitespace, quotes, punctuation and markdown, lower-cased and matched exactly against the three labels. If that fails, the first whole-word label in the output is used ("The sentiment is positive" becomes Positive). Otherwise the output is Invalid and counted as an error.

**Selection.** Long prompts are slow, so all eight designs were scored on a fixed subset of 600 validation reviews (200 per class). The best zero-shot design and the best few-shot design, plus plain zero-shot as a baseline, were then run once on the test set, and the better of the two on validation is the final model. Because 600 reviews is a small sample, the final design was compared with every other design using a 95% bootstrap confidence interval [18] for the macro-F1 difference (2,000 resamples) and an exact McNemar test [19] on the paired predictions.

## 3.3 Llama 3.1 8B fine-tuned with QLoRA

The third method fine-tunes the same Llama model with QLoRA [8] using the Hugging Face PEFT library [20]. The base model is loaded in 4-bit precision (NF4 with double quantization, bfloat16 computation) and frozen. LoRA adapters [7] of rank 16 (α = 32, dropout 0.05) are added to all attention projections (query, key, value, output) and all MLP projections (gate, up, down) in every layer. Only the adapters are trained: 41,943,040 parameters, or 0.52% of the 8.07 billion in the model.

**Input and target.** The input is character for character the plain zero-shot prompt of Section 3.2, with no label definitions and no examples. The notebook asserts this against the prompt saved by the prompting notebook. The only difference between zero-shot Llama and this model is therefore the fine-tuning, which lets us measure what fine-tuning adds. The training target is only the label (`Positive`, `Neutral` or `Negative`) followed by the end-of-turn token. Prompt tokens are masked out of the loss, so the model is trained only on producing the label.

**Training.** We train for one epoch over the 40,000 training reviews (2,500 steps at batch size 16) with 8-bit paged AdamW, learning rate 2e-4 with cosine decay and 100 warm-up steps. Validation loss is computed every 500 steps on the same 600 validation reviews used to choose the prompt. As for BERT, the settings were fixed in advance and nothing was tuned on the test set. Inference uses greedy decoding with at most 8 new tokens and the same extraction rule as the prompted method.

## 3.4 Evaluation

For every model we report per-class precision, recall and F1, and macro- and micro-averaged scores. **Macro-F1 is the main metric** because it gives the three classes equal weight and keeps the difficult Neutral class visible. Because every review receives exactly one label, micro-averaged precision, recall and F1 are the same number, so only micro-F1 is shown. Confusion matrices are given as percentages of each true class and are used to analyze errors, not as a performance metric. Our proposal also listed overall accuracy; following the instructor's feedback we do not report it.

*Experiment 1* is the held-out test set of 5,000 reviews with star labels. *Experiment 2* runs each final model on the 600 AI-labeled reviews and scores the same predictions twice: against the AI labels and against the star labels of the same reviews.

To compare two models on the same test reviews we use the paired tests of Section 3.2: a 95% bootstrap interval for the macro-F1 difference (2,000 resamples of the test reviews) and an exact McNemar test. Inference time is measured on 300 test reviews (100 per class) after an untimed warm-up batch.

# 4. Results

## 4.1 Model selection on validation

**BERT.** Validation macro-F1 rose over the three epochs while validation loss was lowest at epoch 2 (Table 3). Macro-F1 was the selection rule fixed in advance, so epoch 3 was kept. Training took 16.9 minutes.

| Epoch | Validation loss | Validation macro-F1 |
|---:|---:|---:|
| 1 | 0.534 | 0.766 |
| 2 | **0.512** | 0.792 |
| 3 | 0.586 | **0.796** |

: Table 3. BERT checkpoint selection on the 5,000 validation reviews.

**Prompt designs.** Table 4 shows the eight designs. The final design is few-shot with k = 5 examples per class plus definitions (15 examples). It is significantly better than both zero-shot designs and than k = 1, 2 and 7 (for example +0.053 over zero-shot + definitions, 95% CI +0.028 to +0.079, McNemar p < 0.001). Against k = 3 the difference is borderline (+0.023, CI +0.003 to +0.046, p = 0.12). Against plain k = 5 there is no difference (+0.003, CI −0.007 to +0.013, p = 1.0), so adding the definitions to the few-shot prompt was only a tie-break.

| Prompt design | Macro-F1 | Neutral F1 |
|---|---:|---:|
| Zero-shot | 0.680 | 0.444 |
| Zero-shot + definitions | 0.747 | 0.615 |
| Few-shot, k = 1 | 0.761 | 0.621 |
| Few-shot, k = 2 | 0.755 | 0.584 |
| Few-shot, k = 3 | 0.777 | 0.640 |
| Few-shot, k = 5 | 0.797 | 0.689 |
| Few-shot, k = 7 | 0.760 | 0.592 |
| **Few-shot, k = 5 + definitions (final)** | **0.800** | **0.699** |

: Table 4. Prompt designs on 600 validation reviews (k = examples per class).

**QLoRA.** Training took 114.1 minutes in one uninterrupted run. Training and validation loss fell together, and validation loss was still decreasing at the end: 0.241 at step 500 and 0.194 at step 2,500 (Figure 2). On the 600 validation reviews the model reached macro-F1 0.839.

![Figure 2. QLoRA training loss (logged every 25 steps) and validation loss (every 500 steps).](figures/fig3_qlora_loss.png){width=48%}

## 4.2 Experiment 1: held-out test set

Tables 5 and 6 and Figure 3 give the test results. For all three methods the validation and test scores agree closely (BERT 0.796 and 0.783, final prompt 0.800 and 0.783, QLoRA 0.839 and 0.838).

| Method | Macro-P | Macro-R | Macro-F1 | Micro-F1 |
|---|---:|---:|---:|---:|
| BERT, fine-tuned | 0.785 | 0.781 | 0.783 | 0.781 |
| Llama, zero-shot | 0.721 | 0.699 | 0.677 | 0.699 |
| Llama, zero-shot + definitions | 0.767 | 0.756 | 0.756 | 0.756 |
| Llama, few-shot k = 5 + definitions | 0.789 | 0.782 | 0.783 | 0.782 |
| **Llama + QLoRA** | **0.841** | **0.837** | **0.838** | **0.837** |

: Table 5. Test set results (5,000 reviews, star labels). P = precision, R = recall.

| Method | Negative P / R / F1 | Neutral P / R / F1 | Positive P / R / F1 |
|------------------------------|--------------------|--------------------|--------------------|
| BERT, fine-tuned | 0.781 / 0.773 / 0.777 | 0.674 / 0.711 / 0.692 | 0.901 / 0.860 / 0.880 |
| Llama, zero-shot | 0.592 / 0.959 / 0.732 | 0.641 / 0.324 / 0.430 | 0.931 / 0.813 / 0.868 |
| Llama, zero-shot + definitions | 0.707 / 0.880 / 0.784 | 0.657 / 0.605 / 0.630 | 0.939 / 0.782 / 0.853 |
| Llama, few-shot k = 5 + definitions | 0.737 / 0.846 / 0.788 | 0.688 / 0.663 / 0.675 | 0.943 / 0.836 / 0.886 |
| **Llama + QLoRA** | 0.838 / 0.814 / **0.826** | 0.739 / 0.800 / **0.768** | 0.946 / 0.896 / **0.920** |

: Table 6. Per-class precision, recall and F1 on the test set.

![Figure 3. Per-class F1 and macro-F1 on the test set.](figures/fig2_per_class_f1.png){width=80%}

| True class | BERT: Neg / Neu / Pos | Zero-shot: Neg / Neu / Pos | Final prompt: Neg / Neu / Pos | QLoRA: Neg / Neu / Pos |
|---------|-----------------|-----------------|-----------------|-----------------|
| Negative | 77.3 / 21.4 / 1.3 | 95.9 / 3.5 / 0.5 | 84.6 / 14.6 / 0.7 | 81.4 / 18.4 / 0.2 |
| Neutral | **20.7** / 71.1 / 8.2 | **62.1** / 32.4 / 5.5 | **29.3** / 66.3 / 4.3 | **15.2** / 80.0 / 4.9 |
| Positive | 1.0 / 13.0 / 86.0 | 4.1 / 14.6 / 81.3 | 0.9 / 15.5 / 83.6 | 0.5 / 9.8 / 89.6 |

: Table 7. Test confusion matrices as percentages of each true (star) class. Bold: Neutral reviews predicted Negative.

**Paired comparisons.** QLoRA is better than the final prompt by 0.055 macro-F1 (95% CI +0.045 to +0.064; McNemar p < 0.001) and better than BERT by 0.055 (CI +0.046 to +0.065; p < 0.001). Against zero-shot Llama, which uses the identical prompt, the gain from fine-tuning is 0.162 (CI +0.148 to +0.174). BERT and the final prompt cannot be separated: the difference is +0.0002 (CI −0.011 to +0.012), and each model labels about 460 reviews correctly that the other gets wrong (McNemar p = 0.95).

**Output format.** The label-extraction fallback was needed for 518 of the 5,000 zero-shot outputs and for 4,556 of the zero-shot + definitions outputs, because with definitions and no examples the model almost always adds an explanation after the label. The final few-shot design needed the fallback only 4 times, and one output in total was Invalid. Every output of the QLoRA model on validation, test and Experiment 2 (6,200 in total) was a bare label.

## 4.3 Experiment 2: 600 AI-labeled reviews

| Method | Macro-F1 vs AI labels | Neg / Neu / Pos F1 vs AI labels | Macro-F1 vs star labels | Neg / Neu / Pos F1 vs star labels |
|----------------|---------:|----------------------|---------:|----------------------|
| BERT, fine-tuned | 0.803 | 0.824 / 0.698 / 0.886 | 0.788 | 0.793 / 0.689 / 0.882 |
| Llama, final prompt | **0.879** | 0.900 / 0.802 / 0.934 | 0.788 | 0.802 / 0.684 / 0.878 |
| Llama + QLoRA | 0.838 | 0.863 / 0.742 / 0.909 | **0.842** | 0.863 / 0.759 / 0.903 |

: Table 8. The same 600 predictions of each model scored against the AI labels and against the star labels.

The ranking depends on the label source (Table 8). Against the AI labels the prompted model is best; against the star labels of the same reviews QLoRA is best, as on the test set. The prompted model changes by 0.091 between the two label sets, BERT by 0.015 and QLoRA by 0.004.

## 4.4 Cost

| Method | Training time | Seconds per review | Prompt tokens | GPU |
|---|---:|---:|---:|---|
| BERT, fine-tuned | 16.9 min | 0.003 | – | L4 |
| Llama, zero-shot | none | 0.119 | 266 | L4 |
| Llama, zero-shot + definitions | none | 0.142 | – | L4 |
| Llama, few-shot k = 5 + definitions | none | 1.131 | 2,874 | L4 |
| Llama + QLoRA | 114.1 min | 0.056 | 266 | A100 (80 GB) |

: Table 9. Training and inference cost. Timings from different GPUs are not directly comparable.

For the prompted model, three repeated timing runs agreed within 3%. BERT and QLoRA use batch size 32 at inference.

# 5. Discussion

**Neutral is the hard class for every method.** Positive is the easiest class for all models (F1 0.853 to 0.920, precision above 0.90). Neutral is the weakest in every row of Table 6, as the literature on mixed reviews predicts [1]. The confusion matrices show where the errors go: almost never between the two extremes (at most 4.1% in any cell) and mostly between Neutral and Negative. This is why macro-F1 matters here. A metric dominated by the easy Positive class would hide the class a seller most needs to separate from Negative.

**What prompting can and cannot do.** Plain zero-shot Llama has very high Negative recall (0.959) but low Negative precision (0.592), because it sends 62% of Neutral reviews to Negative. Any complaint seems to make a review "negative", which is the kind of label bias Zhao et al. [5] describe. One line of definition per label nearly doubles Neutral recall (0.324 to 0.605) and lifts macro-F1 from 0.677 to 0.756 at almost no cost. Adding 15 examples raises Neutral recall to 0.663 and macro-F1 to 0.783, and Negative precision rises to 0.737 because fewer Neutral reviews land there. The examples also fix the output format: the model stops adding explanations and returns bare labels, which matches the finding of Min et al. [6] that demonstrations mainly teach format and label space. More examples did not always help, since k = 7 fell to 0.760 on validation. When the k = 3 examples were redrawn with four other seeds, validation macro-F1 ranged from 0.749 to 0.779, so which examples are drawn matters about as much as how many, as [5] found. Even the final prompt still predicts 29% of Neutral reviews as Negative, which accounts for 489 of its 1,090 test errors.

**What full fine-tuning of a small model does.** BERT reaches the same macro-F1 as the best prompt, but it gets there differently. Its Neutral recall (0.711) is higher than its Neutral precision (0.674), and its Neutral–Negative errors are nearly symmetric: 20.7% of Neutral reviews are called Negative and 21.4% of Negative reviews are called Neutral. The prompted model errs mostly in one direction. BERT is slightly better on Neutral (F1 0.692 against 0.675) and the prompted model is better on Negative and Positive. The validation history shows diminishing returns: most of the gain is reached by epoch 2, and epoch 3 adds 0.004 macro-F1 while validation loss rises. This suggests that the model is becoming over-confident and that longer training would not help.

**What QLoRA adds.** Fine-tuning Llama improves every class over both other methods. The largest gain is on Neutral: F1 rises from 0.675 (final prompt) to 0.768 and recall from 0.663 to 0.800. Negative recall drops slightly (0.846 to 0.814), but Negative precision rises from 0.737 to 0.838, because Neutral reviews predicted Negative fall from 29.3% to 15.2%. In other words, fine-tuning largely removes the Negative bias that prompting could only reduce. Since the QLoRA model uses the zero-shot prompt, the comparison with zero-shot Llama is the cleanest measure of what training contributes: +0.162 macro-F1, and Neutral F1 from 0.430 to 0.768. The model also learned the output format perfectly, with no fallback needed in 6,200 outputs. Neutral remains its weakest class, with one in five Neutral reviews still misclassified.

**Significance.** QLoRA's lead of 0.055 over both other methods is well outside sampling noise, since both intervals exclude zero by a wide margin. BERT and the best prompt are statistically tied. The practical meaning is that, for this task, an 8-billion-parameter model without training is no better than a 110-million-parameter model with training, and that adapting 0.52% of the large model's weights is enough to beat both.

**Star labels versus AI labels.** The prompted model agrees much more with Claude's labels (0.879) than with the star labels of the same reviews (0.788), and Claude itself agrees with the stars only at macro-F1 0.746. Claude labels 260 of the 600 reviews Negative where the stars give 200, so both LLMs read many 3-star reviews as negative. The two fine-tuned models behave differently. They score about the same against both label sets, and QLoRA scores slightly higher against the stars (0.842) than against Claude (0.838). Against Claude's labels the QLoRA model has Negative precision 0.953 but Negative recall only 0.788: reviews that Claude reads as Negative but that carry three stars, it calls Neutral. BERT shows the same pattern (0.945 and 0.731). The fine-tuned models have learned the star convention they were trained on, including the cases where the rating and the text disagree. Two implications follow. First, part of the Neutral "error" in Experiment 1 is noise in the star labels: a customer can give three stars and still write a clearly unhappy review. Second, the 0.879 is agreement between two language models that share a tendency, not a score against ground truth, so Experiment 2 does not show that the prompted model is the best classifier.

**Cost and recommendations for a seller.** BERT is by far the cheapest method: 17 minutes of training and 0.003 seconds per review, about 380 times faster than the final prompt on the same GPU. The final prompt needs no labeled data and no training, but its prompt is about eleven times longer than zero-shot and it is 9.5 times slower; zero-shot + definitions keeps most of the gain (0.756) at about one-eighth of that cost. QLoRA needs the most training (114 minutes on an A100), but at inference it uses the short zero-shot prompt. For a seller screening many reviews cheaply, fine-tuned BERT is the practical choice. Where labeled data and a large GPU are available, QLoRA gives the best classification quality. Prompting is the option when there is no labeled data at all.

**Limitations.** Each method was run once with one seed, so run-to-run variation is not measured; the confidence intervals reflect only the sampling of test reviews. The prompt design was chosen on 600 validation reviews with one draw of examples per k. Hyperparameters for BERT and QLoRA were fixed in advance and not tuned. QLoRA was trained and timed on an A100 and the other methods on an L4, so its timings are not directly comparable. The data covers one product category and reviews of 100 to 300 words in English, so short reviews are not represented. Experiment 2 has 600 reviews labeled by one AI model with no human check.

**Future work.** (1) Obtain human labels for part of the Experiment 2 set, to separate label noise from model error on 3-star reviews. (2) Repeat training over several seeds for BERT and QLoRA. (3) For prompting, retrieve examples similar to the input, add hard Neutral examples, and apply calibration [5] to reduce the Negative bias. (4) For the fine-tuned models, try loss functions or sampling that focus on hard Neutral reviews, train QLoRA for a second epoch since its validation loss was still falling, and tune the LoRA rank. (5) Read the label from next-token probabilities instead of generated text, which would also give a confidence score so that uncertain reviews can be sent to a person.

# 6. Conclusion

We compared three ways of classifying the sentiment of product reviews on one shared, balanced dataset. Fine-tuning Llama 3.1 8B with QLoRA, which trains 0.52% of the weights, gave the best test macro-F1 (0.838) and the best score on every class. Fine-tuned BERT and the best prompted design reached the same macro-F1 (0.783): BERT at a far lower inference cost, the prompt with no training at all. Prompting improved from 0.677 to 0.783 when label definitions and five examples per class were added, mostly by recovering Neutral reviews that zero-shot called Negative. Neutral was the hardest class for all three methods and was confused mainly with Negative. On the AI-labeled reviews the prompted model agreed more with the AI labels than with the stars, while the fine-tuned models agreed about equally with both, which indicates that fine-tuned models learn the star convention and that some 3-star reviews are negative in their text.

# Team contributions

**Longqi Sun:** fine-tuned BERT. **Quoc Cuong Dinh:** prompted Llama 3.1 8B (eight prompt designs) and the AI labeling of the 600 Experiment 2 reviews. **Bhone Kyaw Si Hein:** Llama 3.1 8B fine-tuned with QLoRA and the paired comparison of the three methods. **All members:** data filtering and cleaning, labeling, balanced sampling, the shared split, and this report.

# References

[1] B. Pang and L. Lee, "Opinion mining and sentiment analysis," *Found. Trends Inf. Retr.*, vol. 2, no. 1–2, pp. 1–135, 2008.

[2] J. Devlin, M.-W. Chang, K. Lee, and K. Toutanova, "BERT: Pre-training of deep bidirectional transformers for language understanding," in *Proc. NAACL-HLT*, 2019, pp. 4171–4186.

[3] A. Grattafiori et al., "The Llama 3 herd of models," arXiv:2407.21783, 2024.

[4] T. B. Brown et al., "Language models are few-shot learners," in *Proc. NeurIPS*, 2020, pp. 1877–1901.

[5] Z. Zhao, E. Wallace, S. Feng, D. Klein, and S. Singh, "Calibrate before use: Improving few-shot performance of language models," in *Proc. ICML*, 2021, pp. 12697–12706.

[6] S. Min et al., "Rethinking the role of demonstrations: What makes in-context learning work?" in *Proc. EMNLP*, 2022, pp. 11048–11064.

[7] E. J. Hu et al., "LoRA: Low-rank adaptation of large language models," in *Proc. ICLR*, 2022.

[8] T. Dettmers, A. Pagnoni, A. Holtzman, and L. Zettlemoyer, "QLoRA: Efficient finetuning of quantized LLMs," in *Proc. NeurIPS*, 2023.

[9] F. Gilardi, M. Alizadeh, and M. Kubli, "ChatGPT outperforms crowd workers for text-annotation tasks," *Proc. Natl. Acad. Sci. U.S.A.*, vol. 120, no. 30, Art. no. e2305016120, 2023.

[10] Y. Hou, J. Li, Z. He, A. Yan, X. Chen, and J. McAuley, "Bridging language and items for retrieval and recommendation," arXiv:2403.03952, 2024.

[11] McAuley Lab, "Amazon-Reviews-2023," Hugging Face Datasets, 2024. [Online]. Available: https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023

[12] Anthropic, "Models overview," Claude Docs. [Online]. Available: https://docs.anthropic.com/en/docs/about-claude/models

[13] J. Cohen, "A coefficient of agreement for nominal scales," *Educ. Psychol. Meas.*, vol. 20, no. 1, pp. 37–46, 1960.

[14] Google, "bert-base-uncased," Hugging Face, 2018. [Online]. Available: https://huggingface.co/google-bert/bert-base-uncased

[15] T. Wolf et al., "Transformers: State-of-the-art natural language processing," in *Proc. EMNLP: System Demonstrations*, 2020, pp. 38–45.

[16] I. Loshchilov and F. Hutter, "Decoupled weight decay regularization," in *Proc. ICLR*, 2019.

[17] Meta, "Llama-3.1-8B-Instruct," Hugging Face, 2024. [Online]. Available: https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct

[18] B. Efron and R. J. Tibshirani, *An Introduction to the Bootstrap*. New York, NY, USA: Chapman & Hall, 1993.

[19] Q. McNemar, "Note on the sampling error of the difference between correlated proportions or percentages," *Psychometrika*, vol. 12, no. 2, pp. 153–157, 1947.

[20] S. Mangrulkar, S. Gugger, L. Debut, Y. Belkada, S. Paul, and B. Bossan, "PEFT: State-of-the-art parameter-efficient fine-tuning methods," 2022. [Online]. Available: https://github.com/huggingface/peft
