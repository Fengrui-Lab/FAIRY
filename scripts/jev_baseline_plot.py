"""Plot a completed or partial suite; never invent data for pending runs."""
import argparse
import json
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args()
    rows=json.loads((a.root/'results.json').read_text(encoding='utf8'))
    rows=[r for r in rows if r['total_tokens'] is not None and r['recovered_yield_loss_pct'] is not None]
    if not rows:
        print('No paired yield/token observations; no chart generated.');return
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,5))
    for setting in sorted({r['setting'] for r in rows}):
        group=[r for r in rows if r['setting']==setting]
        ax.scatter([r['total_tokens']/1e6 for r in group],[100-r['recovered_yield_loss_pct'] for r in group],label=setting,alpha=.7)
    ax.set(xlabel='Total tokens (millions)',ylabel='Recovered yield / oracle (%)',title=f'FAIRY L3-mini: {len(rows)} paired observations')
    ax.legend();ax.grid(alpha=.2);fig.tight_layout()
    fig.savefig(a.root/'yield_tokens.png',dpi=200);fig.savefig(a.root/'yield_tokens.svg');plt.close(fig)
if __name__=='__main__':main()
