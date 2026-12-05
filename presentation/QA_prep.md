# ReviewLens — Q&A preparation

Likely instructor questions with short answers. Every number comes from `report/final_report.md` and the `*/results/` files. Suggested speaker in brackets: **D** = Dinh, **L** = Longqi, **JN** = Bhone Kyaw Si Hein.

Answer in two or three sentences, give one number, and say "that's a limitation" when it is one. Don't defend something the data doesn't support.

---

## 1. Data and labels

**Q1. Why use star ratings as gold labels? Isn't a star a noisy proxy for sentiment?** [D]
Yes, it is noisy, especially at 3 stars. We used stars because they are the only labels available at this scale (1.1 M eligible reviews). Experiment 2 is our check on that noise: Claude, reading only the text, agrees with the stars only at macro-F1 0.746 (Cohen's kappa 0.62), and it labels 260 of 600 reviews Negative where the stars give 200. So some of every model's Neutral errors are really label noise.

**Q2. Why 1–2 = Negative, 3 = Neutral, 4–5 = Positive?**
It is the standard three-way mapping, and it was fixed in the proposal before we saw any results. Its weak point is the 3-star class, which is where most of our errors are.

**Q3. The real data is about two-thirds Positive. Why balance it, and doesn't that make the results unrealistic?** [D]
We balanced it so that every class has enough training data and so that macro-F1 weights the three classes equally. The trade-off is that our test set does not have the real class distribution. On real data, precision for Negative and Neutral would be lower, because there would be many more Positive reviews that could be misclassified into those classes. We did not evaluate on a sample with the natural distribution. That is a limitation.

**Q4. Why only keep reviews of 100–300 words?**
It matches the proposal. Very short reviews ("Great!") carry little signal, and very long ones push the prompts and BERT past their length limits. The effect is that our results apply to medium-length reviews only. BERT truncates only 0.18% of reviews at 384 tokens.

**Q5. Could there be leakage between train and test?**
We removed exact duplicate texts, ignoring case (14,880 of them), before the split. The few-shot examples come only from the training set. We did not group the split by product or by reviewer, so near-duplicates or the same reviewer could appear on both sides. We have not measured whether that happens.

**Q6. Llama was pretrained on web data. Could it already have seen these Amazon reviews?**
That is possible, and we can't rule it out. If it had, it would mainly help the prompted model. But zero-shot is only 0.677 macro-F1, which doesn't look like a model that has memorized the reviews.

## 2. Evaluation

**Q7. Why is micro-F1 equal to accuracy, and why report it at all?** [D]
Every review gets exactly one label, so micro-precision, micro-recall and micro-F1 all equal accuracy. We report only micro-F1 and use macro-F1 as the main metric. Following your feedback we don't report accuracy separately.

**Q8. Are the differences between methods statistically significant?** [D / JN]
Yes, we tested them with paired methods on the same reviews: bootstrap 95% CIs (2,000 resamples) and exact McNemar tests.
- QLoRA vs best prompt: +0.055 (CI 0.045–0.065). This difference is significant.
- QLoRA vs BERT: +0.055 (CI 0.046–0.065). This difference is significant.
- BERT vs best prompt: +0.0002 (CI −0.011 to +0.012, McNemar p = 0.95). They are tied.

**Q9. Did you pick the best prompt on the test set?** [D]
No. We compared eight designs on 600 validation reviews and ran only the finalists on test. Validation 0.800 → test 0.783, so selecting from eight designs overfit very little.

**Q10. You only ran each method once. How do you know the result is stable?**
We don't, and it is a limitation. Our CIs reflect only which test reviews were sampled, not how much results vary between training runs. One data point: four other random draws of the few-shot examples (k = 3) gave validation macro-F1 from 0.749 to 0.779. So for prompting, *which* examples you draw matters about as much as how many.

## 3. Prompted Llama (Dinh)

**Q11. Why does zero-shot do so badly on Neutral?**
The model treats any complaint as Negative. 62% of Neutral test reviews are predicted Negative, and Neutral recall is only 32%. Adding label definitions ("mixed or lukewarm, acceptable but with clear drawbacks") raises Neutral recall to 60% and macro-F1 from 0.677 to 0.756.

**Q12. Why does k = 7 do worse than k = 5?**
k = 7 is 0.040 below the final design, and the CI excludes zero. We think the main reasons are the much longer prompt and *which* examples were drawn (see Q10). We didn't test this further, so we haven't confirmed which reason it is.

**Q13. Did label definitions actually help in the final design?**
Not measurably. Few-shot k = 5 with and without definitions differ by only +0.003 (McNemar p = 1.0), so we kept the definitions only as a tie-break. Definitions matter a lot when there are no examples (+0.079 on test).

**Q14. Your label extraction has a fallback. Isn't that generous to the prompted model?**
All methods use the same rule: an exact match first, then the first whole-word label. The final design needed the fallback for only 4 of 5,000 outputs, and QLoRA never needed it. Zero-shot + definitions needed it for 4,556 outputs because the model writes the label first and then an explanation, so the fallback still reads the label it gave first.

**Q15. Why greedy decoding and Llama 8B rather than a bigger model?**
Greedy decoding makes the output deterministic and reproducible. The 8B model fits on a single Colab GPU, and using it for both prompting and QLoRA means the only difference between those two methods is the fine-tuning.

## 4. BERT (Longqi)

**Q16. Why `bert-base-uncased` and not RoBERTa or DeBERTa?**
BERT is the standard baseline from the proposal. A stronger encoder would probably close part of the gap to QLoRA, and we would try it next.

**Q17. Were BERT's hyperparameters tuned?**
No. They were fixed in advance (3 epochs, lr 2e-5, batch 16, max length 384). The only selection was the best epoch on validation (epoch 3, 0.796). Its test score of 0.783 is close to validation, so it isn't overfit.

**Q18. BERT and the prompt tie at 0.783. Are they making the same mistakes?**
No. Each gets about 460 reviews right that the other gets wrong. BERT's Neutral/Negative errors are symmetric (about 21% in each direction), while the prompted model leans Negative (29% of Neutral → Negative). BERT is better on Neutral, and the prompt is better on Negative and Positive.

## 5. QLoRA (JN)

**Q19. Is it fair to compare QLoRA with BERT? It's a 8B model on an A100.** [JN]
On quality, it is a fair comparison: same data, same split, same test set. On cost it isn't, which is why we report cost separately. QLoRA trained for 114 min on an A100, and BERT trained for 17 min on an L4 and is about 19× faster at inference (0.003 vs 0.056 s/review, on different GPUs). The fair conclusion is that QLoRA is better on quality, and BERT is cheaper.

**Q20. Is it fair to compare QLoRA with prompting? One saw 40,000 labels, the other 15.** [JN]
That difference is the point of the comparison. QLoRA uses exactly the plain zero-shot prompt, so the gain from 0.783 (best prompt) to 0.838 is the value of the labeled data. Most of it is on Neutral: recall rises from 66% to 80%.

**Q21. Only 0.52% of the weights are trained. Why does that work?**
LoRA learns a low-rank update to each attention and MLP projection (rank 16, 42 M parameters), and the frozen 4-bit base model already understands review language. For a 3-way label, the adapter mainly has to learn the task and the star convention, not language itself. Validation loss fell from 0.241 to 0.194, and every output was an exact label.

**Q22. Why only 1 epoch?**
It was set in advance to fit the GPU budget. Validation loss was still falling at the end, so more epochs might help. We didn't test it.

## 6. Experiment 2 and conclusions

**Q23. Isn't Experiment 2 circular? You score an LLM against another LLM's labels.** [D]
Partly, yes, and we say so. The 0.879 means two language models agree; it is not accuracy. What makes the experiment useful is the *contrast*. The prompted model agrees much more with Claude (0.879) than with stars (0.788). The two fine-tuned models agree about equally with both (QLoRA 0.838 vs 0.842; BERT 0.803 vs 0.788). Fine-tuning on stars teaches a model the star convention, including where the stars and the text disagree.

**Q24. Why not use human annotators for Experiment 2?**
We didn't have the time or budget for that in this project. Human labels for the 600 reviews, ideally from two annotators so we could measure their agreement, would be the first thing to add.

**Q25. If a seller asked which one to deploy, what would you say?**
- To screen many reviews cheaply: **BERT** (0.003 s/review, 17 min training).
- If labeled data and a large GPU are available: **QLoRA** (best quality, 0.838).
- With no labeled data at all: **prompting** (0.783, but the slowest per review because of its 2,874-token prompt).

**Q26. What would you do with more time?**
- Run several seeds per method to measure how much results vary between runs.
- Evaluate on a test sample with the natural class distribution and on other product categories.
- Get human labels for Experiment 2.
- Try a stronger encoder (RoBERTa/DeBERTa) and tune QLoRA's epochs.
- Treat sentiment as ordinal, or predict the 5-star rating directly.
