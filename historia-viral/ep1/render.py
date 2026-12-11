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
    parts=[]
    lx=xof('lia',t); dx=xof('davi',t)
    if -100<lx<820:
        parts.append(L.pose(placement=[[1.5,0,lx],[0,1.5,1180+3*math.sin(t*2)],[0,0,1]],action=act,phase=ph,head_angle_deg=3*math.sin(t*1.7)+(-6 if s['dk'] else 0),frame_index=fi,allow_cut=True))
    if -100<dx<820:
        parts.append(D.pose(placement=[[1.5,0,dx],[0,1.5,1180+3*math.sin(t*1.8+1)],[0,0,1]],action=dact,phase=dph,head_angle_deg=3*math.sin(t*1.3+1)+(-8 if s['dk'] else 0),frame_index=fi,allow_cut=True))
    if parts:
        r=R.render_scene((W,H),parts,frame_index=fi); im=np.asarray(r.beauty).astype(np.float32); a=im[...,3:4]/255.
        base=base*(1-a)+im[...,:3]*a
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
