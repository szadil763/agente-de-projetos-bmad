"""Cena de teste (0-10 s): Léo puppet B6 + legendas Archivo Black + áudio real. Fora do portão de revisão do pipeline."""
import sys,subprocess,math,numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,'.')
import b6_puppet as R
W,H,FPS,DUR=720,1280,30,34.0
ch=R.load_character('characters/leo/package.json'); pup=R.Puppet(ch,'front','leo')
def bg(n): return cv2.resize(cv2.cvtColor(cv2.imread(f'imagens/{n}.png'),cv2.COLOR_BGR2RGB),(W,H),interpolation=cv2.INTER_AREA)
sala,dourado,quarto,corredor=bg('sala-noite'),bg('espaco-dourado'),bg('quarto-manha'),bg('corredor')
amp=R.Puppet(R.load_character('characters/leo_amanha/package.json'),'front','amanha')
fila=[R.Puppet(ch,'front',f'leo{i}') for i in range(5)]
# Léo de Amanhã recortado (fundo papel conectado às bordas)
im=cv2.cvtColor(cv2.imread('imagens/leo-amanha-frente.png'),cv2.COLOR_BGR2RGB)
paper=np.median(im[10:100,10:100].reshape(-1,3),0); d=np.linalg.norm(im.astype(np.float32)-paper,axis=2)
m=(d>30).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE); c=max(cs,key=cv2.contourArea)
am=np.zeros(m.shape,np.uint8); cv2.drawContours(am,[c],-1,255,-1); am=cv2.GaussianBlur(am,(0,0),1.5)
x,y,w,h=cv2.boundingRect(c); amanha=np.dstack([im,am])[y:y+h,x:x+w]
S=700/amanha.shape[0]; amanha=cv2.resize(amanha,None,fx=S,fy=S,interpolation=cv2.INTER_AREA).astype(np.float32)
CUES=[(0,1.0,"Segunda, oito da noite."),(1.0,2.19,"O Léo tem um plano:"),(2.19,4.14,"academia, dieta e inglês."),
 (4.14,7.1,"Começa amanhã."),(7.26,8.3,"Por que amanhã?"),(8.38,11.9,"O cérebro vende uma promessa:"),
 (12.18,15.0,"o Léo de amanhã acorda às cinco"),(15.0,17.95,"e ama o que o Léo de hoje odeia."),
 (18.57,19.9,"O amanhã chegou."),(20.14,21.6,"E quem acordou foi o Léo."),(22.03,23.1,"O mesmo Léo."),
 (23.26,25.4,"O cérebro nem pestanejou:"),(25.69,26.6,"oferta nova,"),(26.75,28.0,"depois de amanhã."),(28.33,29.6,"O Léo aceitou."),
 (29.99,31.7,"O Léo de amanhã nunca aparece."),(31.7,34.0,"É um golpe com data marcada.")]
font=ImageFont.truetype('fonts/ArchivoBlack.ttf',47)
def caption(img,text):
    im=Image.fromarray(img); dr=ImageDraw.Draw(im)
    sz=47; f=font
    while dr.textlength(text,font=f)>640 and sz>26: sz-=1; f=ImageFont.truetype('fonts/ArchivoBlack.ttf',sz)
    dr.text((W//2,914),text,font=f,fill='#ffffff',stroke_width=4,stroke_fill='#171319',anchor='ms'); return np.asarray(im)
def over(base,ov,x0,y0):
    h,w=ov.shape[:2]; x1,y1=min(W,x0+w),min(H,y0+h); sx,sy=max(0,-x0),max(0,-y0)
    x0c,y0c=max(0,x0),max(0,y0); o=ov[sy:sy+(y1-y0c),sx:sx+(x1-x0c)]; a=o[...,3:4]/255.
    base[y0c:y1,x0c:x1]=base[y0c:y1,x0c:x1]*(1-a)+o[...,:3]*a
def smooth(a): a=min(1,max(0,a)); return a*a*(3-2*a)
def frame(t):
    if t<6.3: B=sala
    elif t<18.2: B=dourado
    elif t<23.1: B=quarto
    elif t<29.7: B=sala
    else: B=corredor
    scene2=6.3<=t<18.2
    base=B.astype(np.float32)
    M=cv2.getRotationMatrix2D((W/2,H*0.6),0,1.0+0.04*((t%6)/6)); base=cv2.warpAffine(base,M,(W,H),borderMode=cv2.BORDER_REFLECT)
    fi=int(round(t*FPS)); hd=math.sin(t*1.7)*3
    act,ph='rest',1.0; lx=360
    if 1.0<=t<4.0: act,ph='offer',smooth((t-1.0)/0.6)*0.6*(1-smooth((t-3.2)/0.6)*0.9)
    if 4.14<=t<6.3: act,ph='retract',0.5*smooth((t-4.14)/0.5)
    if scene2: lx=470; act,ph='reach',0.7*smooth((t-6.4)/0.6)
    if 12.2<=t<17.9: act,ph='offer',0.5+0.3*math.sin(t*2)
    if 18.2<=t<20.0: act,ph='reach',0.5*smooth((t-18.2)/0.5)
    if 20.1<=t<23.1: act,ph='retract',0.6
    if 23.2<=t<29.7: act,ph='offer',0.5+0.3*math.sin(t*2.5)
    if t>=29.7: act,ph='rest',1.0
    actors=[]
    if t<29.7:
        pl=[[1.5,0,lx],[0,1.5,1180],[0,0,1]]
        if scene2:
            k=smooth((t-6.5)/0.5)
            aa='offer' if t>8.4 else 'rest'; ap=0.5+0.35*math.sin(t*2.4) if t>8.4 else 1.0
            if t>=12.2: aa,ap='reach',0.5+0.3*math.sin(t*1.8)
            actors.append(amp.pose(placement=[[1.5,0,230],[0,1.5,1180+(1-k)*60],[0,0,1]],action=aa,phase=ap,head_angle_deg=math.sin(t*1.3)*4,frame_index=fi,allow_cut=True))
        actors.append(pup.pose(placement=pl,action=act,phase=ph,head_angle_deg=hd,frame_index=fi,allow_cut=True))
    else:
        k=smooth((t-29.7)/1.0); n=1+int(min(4,(t-29.9)/0.5)) if t>=29.9 else 1
        for i in reversed(range(n)):
            sc=1.5*(0.62**i); x=360+i*0+(-60*i if i%2 else 60*i)*0.9; y=1180-i*60
            pl=[[sc,0,360+[0,-215,215,-120,120][i]*(1 if i else 0)],[0,sc,y],[0,0,1]]
            a2='reach' if (i==0 and t>33.0) else 'rest'; p2=0.5 if a2=='reach' else 1.0
            actors.append(fila[i].pose(placement=pl,action=a2,phase=p2,head_angle_deg=(hd if i==0 else 0)+(8 if i==0 and t>33 else 0),frame_index=fi,allow_cut=True))
    r=R.render_scene((W,H),actors,frame_index=fi)
    if False:
        k=smooth((t-6.5)/0.5); fl=math.sin(t*3)*6
        a2=amanha.copy(); a2[...,3]*=k
        over(base,a2,60,int(380+fl+(1-k)*40))
    if 18.2<=t<19.5:  # despertador: flash
        base*= (1.0 if int(t*8)%2 else 0.85)
    over(base,np.asarray(r.beauty).astype(np.float32),0,0)
    out=np.clip(base,0,255).astype(np.uint8)
    for s_,e,tx in CUES:
        if s_<=t<e: out=caption(out,tx)
    return out
p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i','audio/narracao.wav','-t',str(DUR),'-af','apad',
 '-c:v','libx264','-pix_fmt','yuv420p','-crf','18','-c:a','aac','-b:a','160k','-shortest','teste/leo-de-amanha_34s_v2.mp4'],stdin=subprocess.PIPE)
n=int(DUR*FPS)
for i in range(n):
    fr=frame(i/FPS); p.stdin.write(fr.tobytes())
    if i in (150,300,420,520,640,800,990): cv2.imwrite(f'teste/f{i}.png',cv2.cvtColor(fr,cv2.COLOR_RGB2BGR))
p.stdin.close(); p.wait(); print('done')
