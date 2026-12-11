import cv2,numpy as np
def make(name):
    im=cv2.imread(f'imagens/{name}.png'); H,W=im.shape[:2]
    rgb=im.astype(np.float32); border=np.concatenate([rgb[:40].reshape(-1,3),rgb[:,:40].reshape(-1,3),rgb[:,-40:].reshape(-1,3)])
    # papel local por gradiente: suaviza fundo estimando com blur forte das bordas
    paper=cv2.GaussianBlur(cv2.medianBlur(im,101),(0,0),20).astype(np.float32)
    d=np.linalg.norm(rgb-paper,axis=2); g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    fg=((d>34)|(g<110)).astype(np.uint8)
    # corta sombra violeta abaixo dos pés: último pixel escuro
    dark=(g<80); ys=np.nonzero(dark.sum(axis=1)>3)[0]; ymax=ys.max()+4
    fg[ymax:]=0
    f=cv2.morphologyEx(fg,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(15,15)))
    cn,_=cv2.findContours(f,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    cn=[c for c in cn if cv2.contourArea(c)>3000]
    m=np.zeros((H,W),np.uint8); cv2.drawContours(m,cn,-1,255,-1)
    m=cv2.erode(m,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
    m=cv2.GaussianBlur(m,(0,0),1.2)
    x,y,w,h=cv2.boundingRect(np.concatenate(cn))
    rgba=np.dstack([cv2.cvtColor(im,cv2.COLOR_BGR2RGB),m])[y:y+h,x:x+w]
    return rgba
if __name__=='__main__':
    import sys
    for n in ('lia-perfil','davi-perfil'):
        a=make(n); print(n,a.shape); bg=np.full(a.shape[:2]+(3,),(120,160,200),np.uint8)
        al=a[...,3:4]/255.; cv2.imwrite(f'/tmp/claude-0/s/482768795173/scratchpad/cut_{n}.png',cv2.cvtColor((bg*(1-al)+a[...,:3]*al).astype(np.uint8)[::3,::3],cv2.COLOR_RGB2BGR))
