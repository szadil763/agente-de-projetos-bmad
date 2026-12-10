"""Cena de teste (0-10 s): Léo puppet B6 + legendas Archivo Black + áudio real. Fora do portão de revisão do pipeline."""
import sys,subprocess,math,numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,'.')
import b6_puppet as R
W,H,FPS,DUR=720,1280,30,10.0
ch=R.load_character('characters/leo/package.json'); pup=R.Puppet(ch,'front','leo')
def bg(n): return cv2.resize(cv2.cvtColor(cv2.imread(f'imagens/{n}.png'),cv2.COLOR_BGR2RGB),(W,H),interpolation=cv2.INTER_AREA)
sala,dourado=bg('sala-noite'),bg('espaco-dourado')
# Léo de Amanhã recortado (fundo papel conectado às bordas)
im=cv2.cvtColor(cv2.imread('imagens/leo-amanha-frente.png'),cv2.COLOR_BGR2RGB)
paper=np.median(im[10:100,10:100].reshape(-1,3),0); d=np.linalg.norm(im.astype(np.float32)-paper,axis=2)
m=(d>30).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE); c=max(cs,key=cv2.contourArea)
am=np.zeros(m.shape,np.uint8); cv2.drawContours(am,[c],-1,255,-1); am=cv2.GaussianBlur(am,(0,0),1.5)
x,y,w,h=cv2.boundingRect(c); amanha=np.dstack([im,am])[y:y+h,x:x+w]
S=700/amanha.shape[0]; amanha=cv2.resize(amanha,None,fx=S,fy=S,interpolation=cv2.INTER_AREA).astype(np.float32)
CUES=[(0,1.0,"Segunda, oito da noite."),(1.0,2.19,"O Léo tem um plano:"),(2.19,4.14,"academia, dieta e inglês."),
 (4.14,7.1,"Começa amanhã."),(7.26,8.0,"Por que amanhã?"),(8.38,10.0,"O cérebro vende uma promessa:")]
font=ImageFont.truetype('fonts/ArchivoBlack.ttf',47)
def caption(img,text):
    im=Image.fromarray(img); dr=ImageDraw.Draw(im)
    dr.text((W//2,914),text,font=font,fill='#ffffff',stroke_width=4,stroke_fill='#171319',anchor='ms'); return np.asarray(im)
def over(base,ov,x0,y0):
    h,w=ov.shape[:2]; x1,y1=min(W,x0+w),min(H,y0+h); sx,sy=max(0,-x0),max(0,-y0)
    x0c,y0c=max(0,x0),max(0,y0); o=ov[sy:sy+(y1-y0c),sx:sx+(x1-x0c)]; a=o[...,3:4]/255.
    base[y0c:y1,x0c:x1]=base[y0c:y1,x0c:x1]*(1-a)+o[...,:3]*a
def smooth(a): a=min(1,max(0,a)); return a*a*(3-2*a)
def frame(t):
    scene2=t>=6.3
    zoom=1.0+0.04*(t/DUR)
    base=(dourado if scene2 else sala).astype(np.float32)
    M=cv2.getRotationMatrix2D((W/2,H*0.6),0,zoom); base=cv2.warpAffine(base,M,(W,H),borderMode=cv2.BORDER_REFLECT)
    lx=360 if not scene2 else 470
    bob=math.sin(t*2.2)*4
    act,ph='offer',0
    if 1.0<=t<4.0: act,ph='offer',smooth((t-1.0)/0.6)*0.6*(1-smooth((t-3.2)/0.6)*0.9)
    if 4.14<=t<6.3: act,ph='retract',0.5*smooth((t-4.14)/0.5)
    if scene2: act,ph='reach',0.7*smooth((t-6.4)/0.6)
    pl=[[1.5,0,lx],[0,1.5,1180+bob*0.0],[0,0,1]]
    a=pup.pose(placement=pl,action=act,phase=ph,head_angle_deg=math.sin(t*1.7)*3,frame_index=int(round(t*FPS)),allow_cut=True)
    r=R.render_scene((W,H),[a],frame_index=int(round(t*FPS)))
    if scene2:
        k=smooth((t-6.5)/0.5); fl=math.sin(t*3)*6
        a2=amanha.copy(); a2[...,3]*=k
        over(base,a2,60,int(380+fl+ (1-k)*40))
    over(base,np.asarray(r.beauty).astype(np.float32),0,0)
    out=np.clip(base,0,255).astype(np.uint8)
    for s,e,tx in CUES:
        if s<=t<e: out=caption(out,tx)
    return out
p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i','audio/narracao.wav','-t',str(DUR),
 '-c:v','libx264','-pix_fmt','yuv420p','-crf','18','-c:a','aac','-b:a','160k','-shortest','teste/cena_teste_0-10s.mp4'],stdin=subprocess.PIPE)
n=int(DUR*FPS)
for i in range(n):
    fr=frame(i/FPS); p.stdin.write(fr.tobytes())
    if i in (45,150,240): cv2.imwrite(f'teste/f{i}.png',cv2.cvtColor(fr,cv2.COLOR_RGB2BGR))
p.stdin.close(); p.wait(); print('done')
