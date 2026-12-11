"""EP1 completo: Lia e Davi (puppets B6, vista frontal) + 4 cenários + áudio real + legendas alinhadas por pausas."""
import sys,os,json,math,subprocess,re,numpy as np,cv2
from multiprocessing import Pool
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,'.')
import b6_puppet as R
W,H,FPS=720,1280,30; DUR=249.56; NF=int(round(DUR*FPS))
cues=json.load(open('captions.json')); tm=json.load(open('timing.json'))
words=[w for w,_,_ in tm['words']]; wstart=[a for _,a,_ in tm['words']]
speech=tm['speech']
def norm(s): return re.sub(r'\W','',s.lower())
nw=[norm(w) for w in words]
def find(phrase,start=0):
    p=[norm(x) for x in phrase.split()]
    for i in range(start,len(nw)-len(p)+1):
        if nw[i:i+len(p)]==p: return i
    raise ValueError(phrase)
# (frase de entrada, cenário, x da Lia, x do Davi, escuro)
SC=[('Aos dezoito','fabrica',360,None,0),('Ele era o líder','fabrica',230,500,0),('Aí começaram','fabrica',360,None,0),
 ('E nas palestras','sala-palestra',230,500,0),('Até que um dia','fabrica',230,500,0),('O filme era Pearl','cinema',230,500,0),
 ('Só que, depois','cinema',230,500,1),('A gente se virava','rua-orelhao',None,330,0),('Eu esperava aquela','fabrica',360,None,0)]
scenes=[];pos=0
for ph,bg,lx,dx,dk in SC:
    i=find(ph,pos); pos=i; scenes.append(dict(t=wstart[i] if i>0 else 0.0,bg=bg,lx=lx,dx=dx,dk=dk))
scenes[0]['t']=0.0
BG={n:cv2.resize(cv2.cvtColor(cv2.imread(f'imagens/{n}.png'),cv2.COLOR_BGR2RGB),(W,H),interpolation=cv2.INTER_AREA) for n in ('fabrica','sala-palestra','cinema','rua-orelhao')}
font=ImageFont.truetype('fonts/ArchivoBlack.ttf',47); fnote=ImageFont.truetype('fonts/ArchivoBlack.ttf',40)
def sm(a): a=min(1,max(0,a)); return a*a*(3-2*a)
def sc_at(t):
    k=0
    for i,s in enumerate(scenes):
        if s['t']<=t: k=i
    return k
def xof(who,t):
    k=sc_at(t); s=scenes[k]; tgt=s['lx' if who=='lia' else 'dx']; off=-160 if who=='lia' else 880
    tgt=off if tgt is None else tgt
    if k==0: return tgt
    p=scenes[k-1]['lx' if who=='lia' else 'dx']; p=off if p is None else p
    return p+(tgt-p)*sm((t-s['t'])/0.8)
def cue_at(t):
    for i,(c) in enumerate(cues):
        if c['start']<=t<c['end']: return i,c
    return None,None
def speaking(t): return any(a<=t<b for a,b in speech)
ACTS=['offer','reach','receive','retract']
def caption(img,text):
    im=Image.fromarray(img); dr=ImageDraw.Draw(im); sz=47; f=font
    while dr.textlength(text,font=f)>640 and sz>26: sz-=1; f=ImageFont.truetype('fonts/ArchivoBlack.ttf',sz)
    dr.text((W//2,914),text,font=f,fill='#ffffff',stroke_width=4,stroke_fill='#171319',anchor='ms'); return np.asarray(im)
def note(img,text):
    lay=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(lay)
    card=Image.new('RGBA',(520,170),(250,236,160,255)); cd=ImageDraw.Draw(card)
    cd.rectangle([0,0,519,169],outline=(120,90,40,255),width=4)
    cd.text((260,85),text.strip('"'),font=fnote,fill=(60,40,30,255),anchor='mm')
    card=card.rotate(-4,expand=True,resample=Image.BICUBIC); lay.paste(card,(100,420),card)
    base=Image.fromarray(img).convert('RGBA'); base.alpha_composite(lay); return np.asarray(base.convert('RGB'))
import cutouts
CUT={}
def cut(name,flip=False,h=735):
    key=(name,flip,h)
    if key not in CUT:
        a=cutouts.make(name); s=h/a.shape[0]; a=cv2.resize(a,None,fx=s,fy=s,interpolation=cv2.INTER_AREA)
        if flip: a=a[:,::-1].copy()
        CUT[key]=a.astype(np.float32)
    return CUT[key]
def paste(base,a,cx,feet):
    h,w=a.shape[:2]; x0=int(cx-w/2); y0=int(feet-h)
    x1,y1=min(W,x0+w),min(H,y0+h); sx,sy=max(0,-x0),max(0,-y0); X0,Y0=max(0,x0),max(0,y0)
    o=a[sy:sy+(y1-Y0),sx:sx+(x1-X0)]; al=o[...,3:4]/255.
    base[Y0:y1,X0:x1]=base[Y0:y1,X0:x1]*(1-al)+o[...,:3]*al
# plano de câmera: tipos wide / close / perfil; troca a cada ~7-9 s, alinhada ao início de uma legenda
PATTERN=[('wide',7),('perfil',9),('close',6),('wide',6),('perfil',8),('close',6)]
def build_shots():
    starts=[c['start'] for c in cues]; shots=[]
    for k,s in enumerate(scenes):
        t0=s['t']; t1=scenes[k+1]['t'] if k+1<len(scenes) else DUR+1; t=t0; j=k  # varia o início do padrão por cena
        while t<t1-0.01:
            kind,dur=PATTERN[j%len(PATTERN)]; j+=1
            tgt=t+dur
            if tgt>=t1-3: tgt=t1
            else:
                cand=[x for x in starts if abs(x-tgt)<2.5 and x>t+3]
                if cand: tgt=min(cand,key=lambda x:abs(x-tgt))
            shots.append(dict(a=t,b=min(tgt,t1),kind=kind,scene=k,n=len(shots))); t=tgt
    return shots
SHOTS=build_shots()
def shot_at(t):
    for s in SHOTS:
        if s['a']<=t<s['b']: return s
    return SHOTS[-1]
_cache={}
def actors():
    if not _cache:
        _cache['L']=R.Puppet(R.load_character('characters/lia/package.json'),'front','lia')
        _cache['D']=R.Puppet(R.load_character('characters/davi/package.json'),'front','davi')
    return _cache['L'],_cache['D']
def frame(fi):
    t=fi/FPS; L,D=actors(); k=sc_at(t); s=scenes[k]
    base=BG[s['bg']].astype(np.float32)
    if s['dk']: base*=0.72
    z=1.0+0.035*min(1,(t-s['t'])/25.0); M=cv2.getRotationMatrix2D((W/2,H*0.62),0,z); base=cv2.warpAffine(base,M,(W,H),borderMode=cv2.BORDER_REFLECT)
    ci,c=cue_at(t)
    # gesto da narradora: envelope por legenda
    act,ph='rest',1.0; dact,dph='rest',1.0
    if c is not None and speaking(t):
        u=(t-c['start'])/max(0.3,c['end']-c['start']); env=math.sin(math.pi*min(1,max(0,u)))
        act=ACTS[ci%4]; ph=0.75*env
        if ci%3==0: dact=ACTS[(ci//3)%4]; dph=0.5*env
    shot=shot_at(t); lx=xof('lia',t); dx=xof('davi',t); kind=shot['kind']
    feet=1180+3*math.sin(t*2); sway=lambda ph:1.2*math.sin(t*1.5+ph)
    has_l=-100<lx<820; has_d=-100<dx<820
    if kind=='perfil':
        both=has_l and has_d
        if both:
            la=cut('lia-perfil'); da=cut('davi-perfil',flip=True)
            paste(base,la,230,feet+2*math.sin(t*2)); paste(base,da,500,feet+2*math.sin(t*1.8+1))
        elif has_l: paste(base,cut('lia-perfil',flip=True),lx,feet)
        elif has_d: paste(base,cut('davi-perfil',flip=True),dx,feet)
    else:
        parts=[]
        if has_l:
            parts.append(L.pose(placement=[[1.5,0,lx],[0,1.5,feet],[0,0,1]],action=act,phase=ph,head_angle_deg=3*math.sin(t*1.7)+(-6 if s['dk'] else 0),frame_index=fi,allow_cut=True))
        if has_d:
            parts.append(D.pose(placement=[[1.5,0,dx],[0,1.5,1180+3*math.sin(t*1.8+1)],[0,0,1]],action=dact,phase=dph,head_angle_deg=3*math.sin(t*1.3+1)+(-8 if s['dk'] else 0),frame_index=fi,allow_cut=True))
        if parts:
            r_=R.render_scene((W,H),parts,frame_index=fi); im=np.asarray(r_.beauty).astype(np.float32); a_=im[...,3:4]/255.
            base=base*(1-a_)+im[...,:3]*a_
    if kind=='close':
        # alterna quem aparece: Lia quando fala; Davi nos planos ímpares (reação) se estiver em cena
        fx=(dx if (has_d and shot['n']%2==1) else lx if has_l else dx); fx=min(max(fx,160),560)
        zz=1.0+0.55*sm((t-shot['a'])/0.4)*1.0
        M2=cv2.getRotationMatrix2D((fx,560),0,zz); M2[:,2]+=np.array([W/2-fx,0]) if False else 0
        base=cv2.warpAffine(base,M2,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
    out=np.clip(base,0,255).astype(np.uint8)
    if c is not None:
        if c['text'].lstrip().startswith('"') and s['bg']=='fabrica': out=note(out,c['text'])
        out=caption(out,c['text'])
    return out
def work(args):
    a,b,path=args
    p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-pix_fmt','yuv420p','-crf','19',path],stdin=subprocess.PIPE)
    for i in range(a,b): p.stdin.write(frame(i).tobytes())
    p.stdin.close(); p.wait(); return path
if __name__=='__main__':
    os.makedirs('render',exist_ok=True)
    if sys.argv[1]=='check':
        for tt in map(float,sys.argv[2:]): cv2.imwrite(f'render/chk_{tt:.0f}.png',cv2.cvtColor(frame(int(tt*FPS)),cv2.COLOR_RGB2BGR))
        print([ (round(s['t'],1),s['bg']) for s in scenes])
    else:
        n=4; edges=[int(NF*i/n) for i in range(n+1)]
        jobs=[(edges[i],edges[i+1],f'render/seg{i}.mp4') for i in range(n)]
        with Pool(n) as pool: segs=pool.map(work,jobs)
        open('render/list.txt','w').write(''.join(f"file '{os.path.abspath(s)}'\n" for s in segs))
        subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i','render/list.txt','-i','audio/narracao.wav','-c:v','copy','-c:a','aac','-b:a','160k','-shortest','ep1_completo.mp4'],check=True)
        print('done')
