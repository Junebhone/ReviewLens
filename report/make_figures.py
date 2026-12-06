"""Figures for the final report. Run from the repository root: python report/make_figures.py
Needs matplotlib, pandas and Graphviz (dot)."""
import json
import subprocess
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

OUT = 'report/figures/'
plt.rcParams.update({'font.family': 'serif', 'font.size': 9})

# Figure 1: the three pipelines
DOT = r'''
digraph G {
  rankdir=LR; nodesep=0.25; ranksep=0.35; fontname="Times"; compound=true;
  node [shape=box, style="rounded,filled", fillcolor="#f3f3f3", fontname="Times", fontsize=11, margin="0.10,0.06"];
  edge [arrowsize=0.7];
  subgraph cluster_c { label="(c) Llama 3.1 8B fine-tuned with QLoRA"; labelloc=t; labeljust=l; fontsize=12; color="#999999";
    c1 [label="Review text"]; c2 [label="Zero-shot chat prompt\n(instruction only)"];
    c3 [label="Llama 3.1 8B Instruct\n4-bit NF4, frozen\n+ LoRA adapters (r = 16)\n41.9 M weights trained", fillcolor="#dcefdc"];
    c4 [label="Greedy decoding\n(max 8 new tokens)"]; c5 [label="Label extraction\nNeg / Neu / Pos"];
    c1 -> c2 -> c3 -> c4 -> c5; }
  subgraph cluster_b { label="(b) Prompted Llama 3.1 8B (no training)"; labelloc=t; labeljust=l; fontsize=12; color="#999999";
    b1 [label="Review text"]; b2 [label="Chat prompt: instruction\n+ label definitions\n+ k = 5 examples per class"];
    b3 [label="Llama 3.1 8B Instruct\nfrozen, bfloat16", fillcolor="#f5e6d3"];
    b4 [label="Greedy decoding\n(max 8 new tokens)"]; b5 [label="Label extraction\nNeg / Neu / Pos"];
    b1 -> b2 -> b3 -> b4 -> b5; }
  subgraph cluster_a { label="(a) Fine-tuned BERT"; labelloc=t; labeljust=l; fontsize=12; color="#999999";
    a1 [label="Review text"]; a2 [label="WordPiece tokenizer\n(max 384 tokens)"];
    a3 [label="bert-base-uncased\n110 M weights, all trained", fillcolor="#dbe7f5"];
    a4 [label="[CLS] vector\n+ linear head (3 classes)"]; a5 [label="argmax\nNeg / Neu / Pos"];
    a1 -> a2 -> a3 -> a4 -> a5; }
}
'''
subprocess.run(['dot', '-Tpng', '-Gdpi=200', '-o', OUT + 'fig1_pipelines.png'], input=DOT.encode(), check=True)

# Figure 2: per-class F1 on the test set
LABELS = ['Negative', 'Neutral', 'Positive']
q = pd.read_csv('jn_llama_qlora/results/results_summary.csv').set_index('setting')
b = pd.read_csv('longqi_bert/results/results_summary.csv').set_index('setting')
d = pd.read_csv('quoc_llama_prompting/results/results_summary.csv')
print(d.setting.tolist())
d = d.set_index('setting')
rows = [('Llama zero-shot', d.loc[[s for s in d.index if 'test' in s.lower() and 'zero' in s.lower() and 'def' not in s.lower()][0]], '#c9c9c9'),
        ('BERT fine-tuned', b.loc['BERT — test'], '#6b93c4'),
        ('Llama best prompt', d.loc[[s for s in d.index if 'test' in s.lower() and 'k=5' in s.lower().replace(' ', '') and 'def' in s.lower()][0]], '#e0a458'),
        ('Llama + QLoRA', q.loc['QLoRA — test'], '#5a9e5a')]
fig, ax = plt.subplots(figsize=(6.3, 2.5))
for i, (name, r, col) in enumerate(rows):
    vals = [r[f'{l}_f1'] for l in LABELS] + [r['macro_f1']]
    xs = [j + (i - 1.5) * 0.2 for j in range(4)]
    ax.bar(xs, vals, 0.2, label=name, color=col)
    for x, v in zip(xs, vals):
        ax.text(x, v + 0.01, f'{v:.2f}', ha='center', fontsize=6.5)
ax.set_xticks(range(4)); ax.set_xticklabels(LABELS + ['Macro-F1'])
ax.set_ylim(0.3, 1.0); ax.set_ylabel('F1 (test set)')
ax.spines[['top', 'right']].set_visible(False)
ax.legend(ncol=4, frameon=False, loc='upper center', bbox_to_anchor=(0.5, 1.2), fontsize=8)
fig.savefig(OUT + 'fig2_per_class_f1.png', dpi=200, bbox_inches='tight')

# Figure 3: QLoRA training and validation loss
log = json.load(open('jn_llama_qlora/results/train_info.json'))['log']
tr = [(e['step'], e['loss']) for e in log if 'loss' in e]
ev = [(e['step'], e['eval_loss']) for e in log if 'eval_loss' in e]
fig, ax = plt.subplots(figsize=(4.2, 2.2))
ax.plot(*zip(*tr), color='#b8d4b8', lw=0.8, label='Training loss (every 25 steps)')
ax.plot(*zip(*ev), color='#2f6f2f', marker='o', ms=4, label='Validation loss (600 reviews)')
ax.set_xlabel('Training step'); ax.set_ylabel('Cross-entropy loss'); ax.set_ylim(0.1, 0.45)
ax.spines[['top', 'right']].set_visible(False); ax.legend(frameon=False, fontsize=7.5)
fig.savefig(OUT + 'fig3_qlora_loss.png', dpi=200, bbox_inches='tight')
