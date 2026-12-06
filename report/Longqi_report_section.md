# ReviewLens, Part 1: Fine-Tuning BERT for Review Sentiment Classification

Longqi Sun

## 1. Introduction

Online sellers receive more reviews than a person can read, and the reviews that need attention are mixed with many routine positive ones. ReviewLens labels each review Negative, Neutral or Positive. Our team solves this one task in three ways; my part is the conventional fine-tuning method: I add a three-class classification head to `bert-base-uncased` [2] and update all model weights on the shared labeled training split. I wanted to establish a compact supervised baseline and measure what full BERT fine-tuning buys in class-level performance, speed and stability across two label sources.

BERT learns a bidirectional contextual representation by pre-training on unlabeled text and can then be adapted to a classification task with one output layer [2]. This makes it a natural baseline between prompting, which makes no weight updates, and QLoRA, which adapts a much larger language model through a small set of trainable parameters. The main difficulty is the Neutral class. Mixed reviews contain both praise and complaints, and sentiment work has long treated this middle category as harder than the extremes [6]. I therefore used macro-F1 as the model-selection metric so that Neutral counts as much as Negative and Positive.

## 2. Dataset

We all use the same split of the Amazon Reviews 2023 dataset [1] (Cell Phones & Accessories, https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023): 50,000 balanced reviews of 100–300 words, labeled from stars (1–2 Negative, 3 Neutral, 4–5 Positive), split 40,000 / 5,000 / 5,000 for training, validation and held-out testing. The split is fixed with seed 42, and the three methods use the same review IDs. My model receives only the review text; star ratings are used to create the labels but are never included in the input.

Before tokenization, the notebook verifies the required columns, expected row counts, allowed labels, unique review IDs and nonmissing text. It also checks that the training, validation, test and Experiment 2 review IDs are mutually disjoint, preventing accidental overlap between model development and evaluation.

I also use the team's 600-review Experiment 2 set. It contains 200 reviews from each star class outside the main 50,000, and Claude Haiku labeled the text while the stars were hidden. Claude assigned 260 reviews Negative, 169 Neutral and 171 Positive. The same 600 BERT predictions are evaluated once against Claude's AI labels and once against the original star labels. This tests whether the result changes when sentiment is defined from the written text rather than the rating convention.

## 3. Methodology

```mermaid
flowchart LR
    A[Review text] --> B[BERT tokenizer<br/>truncate to 384 tokens]
    B --> C[bert-base-uncased<br/>all weights fine-tuned]
    C --> D[[CLS] representation<br/>3-class classification head]
    D --> E[Class logits]
    E --> F[Argmax label:<br/>Negative / Neutral / Positive]
    G[(40,000 training reviews)] -.-> C
    H[(5,000 validation reviews)] -.-> I[Select checkpoint by<br/>validation macro-F1]
    C --> I
```

*Figure 1. Fine-tuned BERT classification pipeline (dashed: training and model-selection data).* 

**Model and encoding.** I use `bert-base-uncased` through `BertForSequenceClassification` [2], [13]. The model encodes each review, takes the pooled `[CLS]` representation through a three-class classification head, and returns one logit for each label. Prediction uses the label with the largest logit. All BERT and classifier parameters are trainable. The tokenizer uses a maximum length of 384 tokens and dynamic padding within each batch. In the 40,000-review training split, the median length is 163 tokens and the 95th percentile is 307; only 0.18% are longer than 384, so the selected limit retains nearly all review text while reducing unnecessary padding.

**Training.** I fine-tuned the model for three epochs in Google Colab on one NVIDIA L4 with AdamW [17], learning rate 2e-5, training batch size 16, evaluation batch size 32, weight decay 0.01 and 750 linear warmup steps (10% of the 7,500 total steps). The loss is unweighted three-class cross-entropy because the training classes are balanced. The notebook uses PyTorch, Hugging Face Transformers and Datasets, mixed precision, dynamic batch padding and seed 42 for Python, NumPy, PyTorch and the Hugging Face Trainer. Training took 16.89 minutes.

**Model selection and recovery.** The model is evaluated and checkpointed at the end of every epoch. The best checkpoint is selected by validation macro-F1, the notebook can resume from the latest checkpoint after an interruption, and a completed saved model can be reloaded without retraining. Epoch 3 was selected with validation macro-F1 0.796. The test set remains untouched until training and validation are complete.

**Evaluation.** I report per-class precision, recall and F1, together with macro-precision, macro-recall and macro-F1. Macro-F1 is the main metric because it gives Negative, Neutral and Positive equal weight. The executed notebook saves the training history, selected-checkpoint metadata, every validation, test and Experiment 2 prediction, the result summaries and all three confusion matrices. Model prediction time is measured on 300 balanced, pre-tokenized test reviews after an untimed warm-up batch.

## 4. Results

The selected checkpoint reaches validation macro-F1 0.796 and held-out test macro-F1 0.783.

| Epoch | Validation loss | Validation macro-F1 |
|---:|---:|---:|
| 1 | 0.534 | 0.766 |
| 2 | **0.512** | 0.792 |
| 3 | 0.586 | **0.796** |

*Table 1. Validation results used for checkpoint selection.*

Validation macro-F1 rose from 0.766 to 0.792 and then 0.796. Validation loss was lowest at epoch 2 and increased at epoch 3, so the two summaries did not peak together. Because macro-F1 was the pre-specified selection metric, epoch 3 remained selected.

| Test set (5,000 reviews) | Precision | Recall | F1 |
|---|---:|---:|---:|
| Negative | 0.781 | 0.773 | 0.777 |
| Neutral | 0.674 | 0.711 | 0.692 |
| Positive | 0.901 | 0.860 | 0.880 |
| **Macro average** | **0.785** | **0.781** | **0.783** |

*Table 2. Held-out test performance.*

Validation and test agree closely (0.796 vs 0.783 macro-F1), a gap of 0.013. Positive is the strongest class at 0.880 F1. Neutral is the weakest at 0.692, but its recall of 0.711 is higher than its precision of 0.674, so the model finds most Neutral reviews at the cost of assigning Neutral to some reviews from the other classes.

| True class | Predicted Negative | Predicted Neutral | Predicted Positive |
|---|---:|---:|---:|
| Negative | 77.3% | 21.4% | 1.3% |
| Neutral | **20.7%** | 71.1% | 8.2% |
| Positive | 1.0% | 13.0% | 86.0% |

*Table 3. Test confusion matrix, percentage of each true star class.*

Most errors occur next to the correct class rather than between the two extremes. Only 1.3% of Negative reviews are predicted Positive and 1.0% of Positive reviews are predicted Negative. The main error is the boundary between Negative and Neutral: 20.7% of Neutral reviews are called Negative, and 21.4% of Negative reviews are called Neutral.

| Experiment 2 reference labels | Macro-precision | Macro-recall | Macro-F1 |
|---|---:|---:|---:|
| Claude text labels | 0.806 | 0.816 | **0.803** |
| Star labels, same 600 reviews | 0.790 | 0.787 | **0.788** |

*Table 4. BERT on the same 600 Experiment 2 predictions under two reference label sets.*

The same BERT predictions reach macro-F1 0.803 against Claude's text labels and 0.788 against the star labels, a difference of only 0.015. This is the stability across label sources highlighted in the presentation.

At the class level, the F1 values against Claude's labels are 0.824 for Negative, 0.698 for Neutral and 0.886 for Positive; against the star labels they are 0.793, 0.689 and 0.882. The 0.015 macro-F1 difference is therefore driven mainly by the 0.031 increase for Negative, while Neutral and Positive change by less than 0.01.

## 5. Discussion

**Training behavior.** Most of the validation improvement occurs by epoch 2, followed by only a 0.004 macro-F1 increase at epoch 3. At the same time, validation loss rises from 0.512 to 0.586. This does not change the checkpoint decision because macro-F1 is the stated selection rule, but it shows diminishing returns in the third epoch and supports repeating the experiment across seeds before treating the small late-stage gain as stable.

**Per class.** Neutral is the weakest test class at F1 0.692, while Positive is the strongest at 0.880. The main confusion is between Neutral and Negative: 20.7% of Neutral reviews are predicted Negative, and 21.4% of Negative reviews are predicted Neutral. Direct confusion between the two extreme classes is rare.

**Why macro-F1 matters.** Macro-F1 gives each class equal weight and keeps the weaker Neutral result visible instead of allowing the stronger Positive result to dominate the overall evaluation. It is therefore used both for checkpoint selection and for the main test comparison.

**Stars vs AI labels.** BERT is stable across the two reference label sets: 0.803 macro-F1 against Claude and 0.788 against stars on the same reviews. The difference comes mainly from Negative F1 (0.824 vs 0.793); Neutral and Positive change by less than 0.01. Claude and the star labels agree with each other at only about 0.746 macro-F1, so label source is part of the evaluation difficulty. Agreement with an AI labeler is not the same as evaluation against human ground truth.

**Cost and team comparison.** Fine-tuning takes 16.89 minutes on one L4. After preprocessing, model prediction takes 0.00295 seconds per review, about 339 reviews per second at batch size 32. On the shared test set, BERT ties the best prompted Llama design at macro-F1 0.783 and has slightly higher Neutral F1 (0.692 vs 0.675). In the project's measured setup, BERT prediction is about 384 times faster per review than that prompt (1.131 seconds per review on an L4). QLoRA has the highest team macro-F1 at 0.838, 0.055 above BERT, but its timing was measured on a different GPU and is not directly comparable.

**Limitations and future work.** I ran one seed and one main hyperparameter configuration, so the small differences between checkpoints may not repeat exactly. The labels come from star ratings, the model is English and uncased, and 0.18% of training reviews are truncated at 384 tokens. Experiment 2 has only 600 examples and uses AI rather than human labels. I would next (1) repeat training across several seeds, (2) inspect Negative–Neutral errors by review pattern and star rating, (3) obtain human labels for a subset of Experiment 2, (4) test loss functions or sampling strategies focused on hard Neutral examples, and (5) calibrate the predicted probabilities so uncertain reviews can be sent for human review.

## 6. Conclusion

Fine-tuning `bert-base-uncased` for three epochs reached held-out test macro-F1 0.783 after 16.89 minutes of training. Validation and test macro-F1 are close. Neutral is the weakest class at 0.692 F1 and is mainly confused with Negative, while Positive is strongest at 0.880 F1. On the 600 Experiment 2 reviews, BERT changes by only 0.015 macro-F1 between Claude and star reference labels. BERT matches the best prompting result, is much faster in the project's measured prediction setup, and remains 0.055 macro-F1 behind QLoRA.

## References

[1] Y. Hou, J. Li, Z. He, A. Yan, X. Chen, and J. McAuley, "Bridging language and items for retrieval and recommendation," arXiv:2403.03952, 2024.

[2] J. Devlin, M.-W. Chang, K. Lee, and K. Toutanova, "BERT: Pre-training of deep bidirectional transformers for language understanding," in *Proc. NAACL-HLT*, 2019, pp. 4171–4186.

[6] B. Pang and L. Lee, "Opinion mining and sentiment analysis," *Found. Trends Inf. Retr.*, vol. 2, no. 1–2, pp. 1–135, 2008.

[13] T. Wolf et al., "Transformers: State-of-the-art natural language processing," in *Proc. EMNLP: System Demonstrations*, 2020, pp. 38–45.

[17] I. Loshchilov and F. Hutter, "Decoupled weight decay regularization," in *Proc. ICLR*, 2019.
