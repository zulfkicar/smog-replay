"""Generate README assets from archived paired predictions; no fitting or network."""
from pathlib import Path
import numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as md
from matplotlib.ticker import PercentFormatter
root=Path(__file__).resolve().parent/'docs/research';d=pd.read_csv(root/'challenger-pairs.csv',parse_dates=['day'])
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.titlelocation':'left','axes.titleweight':'bold','axes.labelcolor':'#43576b','xtick.color':'#536278','ytick.color':'#536278','axes.axisbelow':True,'savefig.facecolor':'white'})
palette={'y':'#192d41','temp':'#008477','p':'#9a6230','wind':'#5266a1','robust_short':'#984771'}
fig,axes=plt.subplots(2,1,figsize=(10,5.4),sharex=True,sharey=True);fig.subplots_adjust(left=.09,right=.98,top=.80,bottom=.12,hspace=.48)
fig.text(.09,.94,'What did our model see coming?',size=19,weight='bold',color='#192d41')
fig.text(.09,.87,'Next-day PM₂.₅ · daily means across matched monitors only · winter 2025–26',color='#536278')
ymax=d[(d.winter==2025)&d.city.isin(['Karachi','Rawalpindi'])].groupby(['day','city'])[['y','temp','p']].mean().max().max()*1.1
for ax,city in zip(axes,['Karachi','Rawalpindi']):
    g=d[(d.city==city)&(d.winter==2025)];s=g.groupby('day')[['y','temp','p']].mean().asfreq('D')
    for k,title,style in [('p','Persistence',':'),('y','Measured','-'),('temp','Temperature model','--')]:
        ax.plot(s.index,s[k],label=title,color=palette[k],ls=style,lw=1.8)
    ax.set_title(f'{city}   /   {len(g)} station-days',fontsize=11);ax.grid(axis='y',alpha=.22);ax.set_ylabel('µg/m³');ax.set_ylim(0,ymax)
axes[0].legend(loc='upper right',ncol=3,fontsize=8,frameon=False);axes[-1].xaxis.set_major_locator(md.WeekdayLocator(interval=2));axes[-1].xaxis.set_major_formatter(md.DateFormatter('%d %b'));axes[-1].set_xlabel('Target day · Pakistan time')
fig.savefig(root/'forecast-curves.png',dpi=160);plt.close(fig)
fig,ax=plt.subplots(figsize=(9,3.8));fig.subplots_adjust(left=.1,right=.97,bottom=.18,top=.77)
fig.text(.1,.91,'How often was the forecast within a given error?',size=16,weight='bold',color='#192d41')
for k,label,style in [('p','Persistence',':'),('temp','Temperature','-'),('wind','Wind','--'),('robust_short','Robust linear (360)','-.')]:
    e=np.sort(abs(d[k]-d.y));ax.step(np.r_[0,e],np.r_[0,np.arange(1,len(e)+1)/len(e)],where='post',color=palette[k],ls=style,lw=1.8,label=label)
ax.set_xlim(0,100);ax.set_ylim(0,1.02);ax.yaxis.set_major_formatter(PercentFormatter(1));ax.grid(axis='y',alpha=.22);ax.set_xlabel('Absolute error (µg/m³); horizontal display capped at 100');ax.set_ylabel('Share of 616 station-days');ax.legend(frameon=False,loc='lower right',fontsize=9);fig.savefig(root/'error-curves.png',dpi=160);plt.close(fig)
