"""Paired comparisons of the three final models on the shared test set (report Section 4.2).

For each pair: macro-F1 difference, 95% bootstrap interval (2,000 resamples of the 5,000 test
reviews, same resamples for both models) and the exact McNemar test on the discordant reviews.
Reads the prediction files each notebook writes. Run from the repository root:

    python report/paired_tests.py
"""
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import f1_score

LABELS = ['Negative', 'Neutral', 'Positive']
gold = pd.read_csv('shared_data/test.csv').set_index('review_id').label
PREDS = {
    'QLoRA': 'jn_llama_qlora/outputs/preds_test.csv',
    'best prompt': 'quoc_llama_prompting/outputs/preds_test_def_few_shot_k5.csv',
    'zero-shot': 'quoc_llama_prompting/outputs/preds_test_zero_shot.csv',
    'BERT': 'longqi_bert/outputs/preds_test.csv',
}
y = gold.to_numpy()
P = {k: pd.read_csv(f).set_index('review_id').pred.reindex(gold.index).to_numpy() for k, f in PREDS.items()}
assert all(pd.notna(p).all() for p in P.values()), 'a model is missing predictions for some test reviews'


def f1(pred, idx=slice(None)):
    return f1_score(y[idx], pred[idx], labels=LABELS, average='macro', zero_division=0)


def compare(a, b, n_boot=2000, seed=42):
    rng = np.random.default_rng(seed)
    diffs = [f1(P[a], i) - f1(P[b], i) for i in (rng.integers(0, len(y), len(y)) for _ in range(n_boot))]
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    a_only = int(((P[a] == y) & (P[b] != y)).sum())
    b_only = int(((P[a] != y) & (P[b] == y)).sum())
    p = binomtest(a_only, a_only + b_only).pvalue
    print(f'{a} - {b}: {f1(P[a]) - f1(P[b]):+.4f}  95% CI {lo:+.3f} to {hi:+.3f}  '
          f'discordant {a_only}/{b_only}  McNemar p = {p:.3g}')


for a, b in [('QLoRA', 'best prompt'), ('QLoRA', 'BERT'), ('QLoRA', 'zero-shot'), ('best prompt', 'BERT')]:
    compare(a, b)
