"""Alinha as legendas do roteiro ao áudio (heurística por pausas, sem transcrição)."""
import re,subprocess,json,sys
txt=open('fala-ep1.txt').read()
out=subprocess.run(['ffmpeg','-hide_banner','-i','audio/narracao.wav','-af','silencedetect=noise=-35dB:d=0.2','-f','null','-'],capture_output=True,text=True).stderr
st=[float(x) for x in re.findall(r'silence_start: ([\d.]+)',out)]; en=[float(x) for x in re.findall(r'silence_end: ([\d.]+)',out)]
DUR=249.56
sil=[(a,b) for a,b in zip(st,en) if b>a]
# fala = complemento das pausas
speech=[];t=0.0
for a,b in sil:
    if a>t: speech.append((t,a))
    t=b
if t<DUR: speech.append((t,DUR))
total=sum(b-a for a,b in speech)
# palavras com peso por caracteres
words=[];
for para in txt.split('\n\n'):
    ws=para.split()
    for i,w in enumerate(ws): words.append((w,len(re.sub(r'\W','',w))+1))
W=sum(x[1] for x in words)
def speech_to_time(s):
    for a,b in speech:
        d=b-a
        if s<=d: return a+s
        s-=d
    return DUR
# tempo de início/fim de cada palavra
cum=0;wt=[]
for w,c in words:
    wt.append((speech_to_time(cum/W*total),speech_to_time((cum+c)/W*total))); cum+=c
# chunks de legenda: sentenças, depois por tamanho
chunks=[];idx=0
for para in txt.split('\n\n'):
    sents=re.findall(r'[^.?!:]+[.?!:]*"?',para.replace('\n',' '))
    for s in sents:
        ws=s.split()
        if not ws: continue
        cur=[]
        for w in ws:
            cur.append(w)
            if len(' '.join(cur))>=30 and not w.endswith(','): pass
            if len(' '.join(cur))>=34 or (w.endswith(',') and len(' '.join(cur))>=18):
                chunks.append((' '.join(cur),idx,idx+len(cur))); idx+=len(cur); cur=[]
        if cur:
            if chunks and len(cur)<=2 and len(chunks[-1][0])+len(' '.join(cur))<42 and chunks[-1][2]==idx:
                t0,i0,i1=chunks[-1]; chunks[-1]=(t0+' '+' '.join(cur),i0,i1+len(cur))
            else: chunks.append((' '.join(cur),idx,idx+len(cur)))
            idx+=len(cur)
assert idx==len(words),(idx,len(words))
# fronteiras: snap à pausa mais próxima (±0.8 s)
def snap(t):
    best=None
    for a,b in sil:
        m=(a+b)/2
        if abs(m-t)<=0.8 and (best is None or abs(m-t)<abs(best-t)): best=m
    return best if best is not None else t
cues=[]
for k,(text,i0,i1) in enumerate(chunks):
    s=wt[i0][0]; e=wt[i1-1][1]
    cues.append([s,e,text])
for k in range(1,len(cues)):
    b=snap((cues[k-1][1]+cues[k][0])/2); cues[k-1][1]=b; cues[k][0]=b
cues[0][0]=0.0; cues[-1][1]=DUR
# remove sobreposição / cola legendas
for k in range(len(cues)): 
    if cues[k][1]<=cues[k][0]: cues[k][1]=cues[k][0]+0.3
json.dump([dict(start=round(a,3),end=round(b,3),text=c) for a,b,c in cues],open('captions.json','w'),ensure_ascii=False,indent=1)
json.dump({'words':[(w,round(a,3),round(b,3)) for (w,_),(a,b) in zip(words,wt)],'speech':speech,'silences':sil},open('timing.json','w'),ensure_ascii=False)
print(len(cues),'legendas;',len(words),'palavras;',round(total,1),'s de fala'); print(cues[:6]); print(cues[-3:])
